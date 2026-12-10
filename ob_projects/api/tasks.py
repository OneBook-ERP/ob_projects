import re
from datetime import datetime, timedelta

import frappe
from frappe import _
from frappe.desk.form import assign_to
from frappe.utils import cint, escape_html, get_datetime, getdate
from frappe.utils.html_utils import sanitize_html

from ob_projects.api.access import assert_can_read_task, assert_internal, is_internal, is_project_owner
from ob_projects.api.cards import get_task_cards, users_info
from ob_projects.api.concurrency import retry_on_conflict
from ob_projects.api.github import project_repositories, task_commits
from ob_projects.api.github_issues import can_open_issue, issue_for_task, share_comment
from ob_projects.api.lifecycle import (
	actor_role_for,
	allowed_transitions,
	apply_transition,
	attachments_for_logs,
)
from ob_projects.notifications import notify_clarification, notify_comment
from ob_projects.realtime import publish_task_change

# Fields a team member may edit directly. Status and review bookkeeping are
# deliberately absent: those only change through transition_task.
EDITABLE_TASK_FIELDS = (
	"subject",
	"description",
	"project",
	"task_type",
	"ob_work_nature",
	"task_size",
	"ob_module",
	"ob_repository",
	"ob_team",
	"ob_activity_type",
	"priority",
	"exp_end_date",
	"context_module",
	"context_doctype",
	"context_record",
)


@frappe.whitelist(methods=["POST"])
@retry_on_conflict
def quick_add_task(
	subject,
	project,
	assignee=None,
	assignees=None,
	exp_end_date=None,
	task_type=None,
	task_size=None,
	ob_module=None,
	ob_repository=None,
	ob_team=None,
	priority=None,
	ob_work_nature=None,
	description=None,
	checklist=None,
	planned_start=None,
	planned_end=None,
):
	return add_task(
		subject,
		project,
		assignee=assignee,
		assignees=assignees,
		exp_end_date=exp_end_date,
		task_type=task_type,
		task_size=task_size,
		ob_module=ob_module,
		ob_repository=ob_repository,
		ob_team=ob_team,
		priority=priority,
		ob_work_nature=ob_work_nature,
		description=description,
		checklist=checklist,
		planned_start=planned_start,
		planned_end=planned_end,
	)


def add_task(
	subject,
	project,
	assignee=None,
	assignees=None,
	exp_end_date=None,
	task_type=None,
	task_size=None,
	ob_module=None,
	ob_repository=None,
	ob_team=None,
	priority=None,
	ob_work_nature=None,
	description=None,
	checklist=None,
	planned_start=None,
	planned_end=None,
):
	"""quick_add_task without the retry, for callers that already wear one."""
	assert_internal()
	subject = (subject or "").strip()
	if not subject:
		frappe.throw(_("Give the task a subject."))
	if not project:
		frappe.throw(_("Pick the project this task belongs to."))
	if not frappe.has_permission("Task", "create"):
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	if not frappe.has_permission("Project", "read", project):
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	people = _people(assignee, assignees)

	task = frappe.get_doc(
		doctype="Task",
		subject=subject,
		project=project,
		exp_end_date=exp_end_date or None,
		task_type=task_type or None,
		ob_work_nature=ob_work_nature or None,
		task_size=task_size or None,
		ob_module=ob_module or None,
		ob_repository=ob_repository or None,
		ob_team=ob_team or None,
		description=description or None,
	)
	if priority:
		task.priority = priority
	for label in frappe.parse_json(checklist) or []:
		label = str(label).strip()
		if label:
			task.append("checklist_items", {"label": label})
	task.insert()
	_adopt_description_images(task)

	if people:
		_set_assignees(task, people)
	if planned_start:
		# A task created with a time goes straight into someone's day.
		from ob_projects.api.blocks import create_block

		start, end = _slot(planned_start, planned_end)
		create_block(from_time=start, to_time=end, task=task.name, user=people[0] if people else frappe.session.user)
	return _card(task.name)


@frappe.whitelist(methods=["POST"])
@retry_on_conflict
def assign_task(task_name, assignee=None, assignees=None):
	"""Set who works on a task. `assignees` replaces the whole list; a lone `assignee` replaces it with one person."""
	task = _writable_task(task_name)
	_set_assignees(task, _people(assignee, assignees))
	return _card(task.name)


@frappe.whitelist(methods=["POST"])
@retry_on_conflict
def update_task(task_name, fields):
	assert_internal()
	fields = frappe.parse_json(fields) or {}
	rejected = sorted(set(fields) - set(EDITABLE_TASK_FIELDS))
	if rejected:
		frappe.throw(_("These fields can't be edited here: {0}").format(", ".join(rejected)))

	task = frappe.get_doc("Task", task_name)
	if not frappe.has_permission("Task", "write", task):
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	if "subject" in fields and not (fields["subject"] or "").strip():
		frappe.throw(_("A task needs a subject."))

	task.update({field: (value if value != "" else None) for field, value in fields.items()})
	_align_schedule(task, fields)
	task.save()
	return _card(task.name)


def _align_schedule(task, fields):
	"""Resizing a task resizes the sittings it hasn't been paid for yet: the
	blocks are what the timeline and the timesheet read."""
	if "task_size" not in fields or not task.task_size:
		return
	minutes = cint(frappe.db.get_value("Task Size", task.task_size, "minutes"))
	if not minutes:
		return
	for name, start in frappe.get_all(
		"OB Time Entry",
		filters={"task": task.name, "timesheet": ["is", "not set"]},
		fields=["name", "from_time"],
		as_list=True,
	):
		frappe.db.set_value(
			"OB Time Entry", name, "to_time", get_datetime(start) + timedelta(minutes=minutes), update_modified=False
		)


@frappe.whitelist(methods=["POST"])
@retry_on_conflict
def set_checklist(task_name, items):
	task = _writable_task(task_name)
	task.set("checklist_items", [])
	for item in frappe.parse_json(items) or []:
		label = str(item.get("label") or "").strip()
		if label:
			task.append("checklist_items", {"label": label, "is_complete": 1 if item.get("is_complete") else 0})
	task.save()
	return _checklist(task)


@frappe.whitelist(methods=["POST"])
@retry_on_conflict
def toggle_checklist_item(task_name, row_name, is_complete):
	task = _writable_task(task_name)
	row = next((row for row in task.checklist_items if row.name == row_name), None)
	if not row:
		frappe.throw(_("That checklist item no longer exists."))
	row.is_complete = 1 if frappe.parse_json(is_complete) else 0
	task.save()
	return _checklist(task)


@frappe.whitelist(methods=["POST"])
@retry_on_conflict
def delete_task(task_name):
	task = _writable_task(task_name)
	if not _may_delete(task):
		frappe.throw(
			_("Only the project owner or the person who created this task can delete it."), frappe.PermissionError
		)
	if _is_started(task):
		frappe.throw(_("Work on this task has started, so it can no longer be deleted."))
	# Review history, UAT entries and planned blocks link to the task and would
	# block the delete. Frappe removes the task's assignments, comments and
	# notifications itself.
	frappe.db.delete("OB Time Entry", {"task": task.name})
	frappe.db.delete("Task Cycle Log", {"task": task.name})
	frappe.db.delete("Client UAT Queue", {"task": task.name})
	frappe.delete_doc("Task", task.name, ignore_permissions=True)
	return {"deleted": task_name}


@frappe.whitelist(methods=["POST"])
@retry_on_conflict
def request_clarification(task_name, question):
	"""Flag that the task can't move until someone answers a question."""
	task = _writable_task(task_name)
	question = (question or "").strip()
	if not question:
		frappe.throw(_("Say what needs clarifying."))

	task.db_set(
		{"needs_clarification": 1, "clarification_question": question, "clarification_requested_by": frappe.session.user}
	)
	task.add_comment(
		"Comment", f"<p><strong>Needs clarification:</strong> {escape_html(question)}</p>", comment_email=frappe.session.user
	)
	notify_clarification(task, question)
	publish_task_change(task.name)
	return _card(task.name)


@frappe.whitelist(methods=["POST"])
@retry_on_conflict
def resolve_clarification(task_name, answer=None):
	task = _writable_task(task_name)
	answer = (answer or "").strip()
	requested_by = task.clarification_requested_by

	task.db_set({"needs_clarification": 0, "clarification_question": None, "clarification_requested_by": None})
	note = f"<p><strong>Clarified:</strong> {escape_html(answer)}</p>" if answer else "<p><strong>Marked as clarified.</strong></p>"
	task.add_comment("Comment", note, comment_email=frappe.session.user)
	notify_clarification(task, answer, resolved=True, requested_by=requested_by)
	publish_task_change(task.name)
	return _card(task.name)


@frappe.whitelist()
def get_task_detail(task_name):
	task = frappe.get_doc("Task", task_name)
	assert_can_read_task(task)
	internal = is_internal()

	card = _card(task.name)
	if not internal:
		for field in ("last_rejection_reason", "clarification_question", "clarification_requested_by"):
			card.pop(field, None)

	cycle_log = frappe.get_all(
		"Task Cycle Log",
		filters={"task": task.name},
		fields=["name", "from_status", "to_status", "actor", "actor_role", "reason", "timestamp"],
		order_by="timestamp desc, creation desc",
	)
	# A send-back usually carries screenshots of what was wrong; they are the
	# point of the row for whoever picks the work up again.
	shots = attachments_for_logs([row.name for row in cycle_log])
	for row in cycle_log:
		row.attachments = shots.get(row.name, [])
	comments = frappe.get_all(
		"Comment",
		filters={"reference_doctype": "Task", "reference_name": task.name, "comment_type": "Comment"},
		fields=["name", "content", "comment_email", "creation"],
		order_by="creation desc",
	)
	people = users_info(
		{row.actor for row in cycle_log} | {row.comment_email for row in comments} | {task.clarification_requested_by}
	)
	for row in cycle_log:
		row.actor_info = people.get(row.actor)
	for row in comments:
		row.author = people.get(row.comment_email)
	if internal:
		card["clarification_requested_by_info"] = people.get(task.clarification_requested_by)

	return {
		"task": {**card, "description": task.description, "ob_repository": task.get("ob_repository")},
		"repositories": project_repositories(task.project) if internal and task.project else [],
		"checklist": _checklist(task),
		"cycle_log": cycle_log,
		"comments": comments,
		"attachments": _attachments(task.name) if internal else [],
		# Commits that name this task in their message; code is the team's business.
		"commits": task_commits(task.name) if internal else [],
		"github": issue_for_task(task.name) if internal else None,
		"can_open_issue": internal and can_open_issue(task),
		"uat": _latest_uat_entry(task.name),
		"transitions": allowed_transitions(task) if internal else [],
		"can_edit": internal and bool(frappe.has_permission("Task", "write", task)),
		"can_delete": internal and _can_delete(task),
		# Clients who never open the portal tell the owner instead, who records it.
		"can_decide_for_client": internal and is_project_owner(task),
		"is_internal": internal,
		"context_record_visible": _context_record_visible(task),
	}


@frappe.whitelist(methods=["POST"])
@retry_on_conflict
def add_comment(task_name, content):
	task = frappe.get_doc("Task", task_name)
	assert_can_read_task(task)
	content = sanitize_html(content or "")
	if not frappe.utils.strip_html(content).strip():
		frappe.throw(_("Write something before posting."))
	notify_comment(task, content)
	comment = task.add_comment("Comment", content, comment_email=frappe.session.user)
	share_comment(task.name, content)
	return {"name": comment.name}


def _adopt_description_images(task):
	"""Images pasted into a new task's description were uploaded before the task
	existed, so they arrive unattached and are attached to it here. Only the
	creator's own loose files are taken, as with a send-back's screenshots."""
	urls = set(re.findall(r'src="(/(?:private/)?files/[^"]+)"', task.description or ""))
	if not urls:
		return
	for name in frappe.get_all(
		"File",
		filters={"file_url": ["in", list(urls)], "owner": frappe.session.user, "attached_to_name": ["is", "not set"]},
		pluck="name",
	):
		frappe.db.set_value(
			"File", name, {"attached_to_doctype": "Task", "attached_to_name": task.name}, update_modified=False
		)


def _people(assignee, assignees):
	people = frappe.parse_json(assignees) if assignees is not None else ([assignee] if assignee else [])
	people = list(dict.fromkeys(user for user in (people or []) if user))
	for user in people:
		if not frappe.db.get_value("User", user, "enabled"):
			frappe.throw(_("{0} isn't an active user.").format(user))
	return people


def _open_assignees(task_name):
	return frappe.get_all(
		"ToDo",
		filters={"reference_type": "Task", "reference_name": task_name, "status": "Open"},
		pluck="allocated_to",
		order_by="creation asc",
	)


def _set_assignees(task, people):
	current = _open_assignees(task.name)
	for user in current:
		if user not in people:
			assign_to._remove("Task", task.name, user, ignore_permissions=True)
	missing = [user for user in people if user not in current]
	if missing:
		assign_to._add({"assign_to": missing, "doctype": "Task", "name": task.name}, ignore_permissions=True)

	task.reload()
	# Assigning is what makes a new task workable, so it also moves the task out
	# of "Created" — without this a task would sit in To Do with no legal move.
	if people and task.cycle_status == "Created":
		apply_transition(task, "Assigned", actor_role=actor_role_for(task))


def _can_delete(task):
	return _may_delete(task) and not _is_started(task)


def _may_delete(task):
	return bool(frappe.has_permission("Task", "delete", task)) and (
		is_project_owner(task) or task.owner == frappe.session.user
	)


# Once work has begun the task carries its history: time on timesheets, review
# rounds, an issue on GitHub. Deleting it would take that history with it.
NOT_STARTED = {"Created", "Assigned"}


def _is_started(task):
	return task.get("cycle_status") not in NOT_STARTED or bool(
		frappe.db.exists("Timesheet Detail", {"task": task.name, "docstatus": ["<", 2]})
	)


def _slot(planned_start, planned_end):
	try:
		start, end = get_datetime(planned_start), get_datetime(planned_end)
	except Exception:
		start = end = None
	if not start or not end:
		frappe.throw(_("Pick a start and an end time."))
	if end <= start:
		frappe.throw(_("The end time must be after the start time."))
	return start, end


def _writable_task(task_name):
	assert_internal()
	task = frappe.get_doc("Task", task_name)
	if not frappe.has_permission("Task", "write", task):
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	return task


def _card(task_name):
	return get_task_cards({"name": task_name})[0]


def _checklist(task):
	return [
		{"name": row.name, "label": row.label, "is_complete": row.is_complete}
		for row in sorted(task.checklist_items, key=lambda row: row.idx)
	]


def _attachments(task_name):
	return frappe.get_all(
		"File",
		filters={"attached_to_doctype": "Task", "attached_to_name": task_name},
		fields=["name", "file_name", "file_url", "file_size", "is_private", "owner", "creation"],
		order_by="creation desc",
	)


def _latest_uat_entry(task_name):
	rows = frappe.get_all(
		"Client UAT Queue",
		filters={"task": task_name},
		fields=["name", "client_decision", "client_comment", "approved_by", "approved_on", "creation"],
		order_by="creation desc",
		limit=1,
	)
	return rows[0] if rows else None


def _context_record_visible(task):
	if not (task.context_doctype and task.context_record):
		return False
	try:
		return bool(frappe.has_permission(task.context_doctype, "read", task.context_record))
	except frappe.DoesNotExistError:
		return False
