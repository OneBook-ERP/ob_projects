from datetime import datetime, timedelta

import frappe
from frappe import _
from frappe.desk.form import assign_to
from frappe.utils import cint, escape_html, get_datetime, getdate
from frappe.utils.html_utils import sanitize_html

from ob_projects.api.access import assert_can_read_task, assert_internal, is_internal, is_project_owner
from ob_projects.api.cards import get_task_cards, users_info
from ob_projects.api.concurrency import retry_on_conflict
from ob_projects.api.lifecycle import actor_role_for, allowed_transitions, apply_transition
from ob_projects.notifications import notify_clarification, notify_comment
from ob_projects.realtime import publish_task_change

# Fields a team member may edit directly. Status and review bookkeeping are
# deliberately absent: those only change through transition_task.
EDITABLE_TASK_FIELDS = (
	"subject",
	"description",
	"project",
	"task_type",
	"task_size",
	"ob_module",
	"ob_activity_type",
	"priority",
	"planned_date",
	"planned_start",
	"planned_end",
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
	planned_date=None,
	task_type=None,
	task_size=None,
	ob_module=None,
	priority=None,
	description=None,
	checklist=None,
	planned_start=None,
	planned_end=None,
):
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
		planned_date=planned_date or None,
		task_type=task_type or None,
		task_size=task_size or None,
		ob_module=ob_module or None,
		description=description or None,
	)
	if priority:
		task.priority = priority
	if planned_start:
		start, end = _slot(planned_start, planned_end)
		task.update({"planned_start": start, "planned_end": end, "planned_date": start.date()})
	for label in frappe.parse_json(checklist) or []:
		label = str(label).strip()
		if label:
			task.append("checklist_items", {"label": label})
	task.insert()

	if people:
		_set_assignees(task, people)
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
def assign_and_schedule(task_name, assignee, planned_start, planned_end, from_user=None, keep_others=False):
	"""Put a task in someone's time slot — the Team view's single move.

	Dragged from another person's row (`from_user`), only that person is swapped
	and co-assignees stay. Dropped from the backlog or picked in a slot, the task
	goes to `assignee` alone, unless they are already on it or `keep_others` says
	to add them to the people already working on it.
	"""
	task = _writable_task(task_name)
	start, end = _slot(planned_start, planned_end)
	[assignee] = _people(assignee, None) or [None]
	if not assignee:
		frappe.throw(_("Pick who should do this task."))

	current = _open_assignees(task.name)
	if from_user and from_user in current:
		people = list(dict.fromkeys(assignee if user == from_user else user for user in current))
	elif assignee in current:
		people = current
	elif frappe.parse_json(keep_others) and current:
		people = [*current, assignee]
	else:
		people = [assignee]

	_set_assignees(task, people)
	task.reload()
	task.update({"planned_start": start, "planned_end": end, "planned_date": start.date()})
	task.save()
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
	"""Keep the planned day, the slot on the timeline and the task's size in step.

	The timeline reads `planned_start`/`planned_end`, so an edit elsewhere in the
	task has to move them too: clearing the day takes the task off the timeline,
	moving the day carries the slot with it, and resizing the task stretches the
	block it already occupies.
	"""
	if fields.get("planned_start"):
		task.planned_date = get_datetime(fields["planned_start"]).date()
		return

	if "planned_date" in fields and not fields["planned_date"]:
		task.planned_start = None
		task.planned_end = None
		return

	if not task.planned_start:
		return

	if fields.get("planned_date"):
		# The time of day and the length stay; only the date moves.
		start = get_datetime(task.planned_start)
		end = get_datetime(task.planned_end) if task.planned_end else None
		new_day = getdate(fields["planned_date"])
		task.planned_start = datetime.combine(new_day, start.time())
		if end:
			task.planned_end = get_datetime(task.planned_start) + (end - start)

	if "task_size" in fields and "planned_end" not in fields:
		minutes = frappe.db.get_value("Task Size", task.task_size, "minutes") if task.task_size else None
		if minutes:
			task.planned_end = get_datetime(task.planned_start) + timedelta(minutes=cint(minutes))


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
	if not _can_delete(task):
		frappe.throw(
			_("Only the project owner or the person who created this task can delete it."), frappe.PermissionError
		)
	# Review history and UAT entries link to the task and would block the delete.
	# Frappe removes the task's assignments, comments and notifications itself.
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
		"task": {**card, "description": task.description},
		"checklist": _checklist(task),
		"cycle_log": cycle_log,
		"comments": comments,
		"attachments": _attachments(task.name) if internal else [],
		"uat": _latest_uat_entry(task.name),
		"transitions": allowed_transitions(task) if internal else [],
		"can_edit": internal and bool(frappe.has_permission("Task", "write", task)),
		"can_delete": internal and _can_delete(task),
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
	return {"name": comment.name}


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
	return bool(frappe.has_permission("Task", "delete", task)) and (
		is_project_owner(task) or task.owner == frappe.session.user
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
