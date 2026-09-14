import frappe
from frappe import _
from frappe.desk.form import assign_to
from frappe.utils import get_datetime
from frappe.utils.html_utils import sanitize_html

from ob_projects.api.access import assert_can_read_task, assert_internal, is_internal
from ob_projects.api.cards import get_task_cards, users_info
from ob_projects.api.lifecycle import actor_role_for, allowed_transitions, apply_transition
from ob_projects.notifications import notify_comment

# Fields a team member may edit directly. Status and review bookkeeping are
# deliberately absent: those only change through transition_task.
EDITABLE_TASK_FIELDS = (
	"subject",
	"description",
	"project",
	"task_type",
	"planned_date",
	"planned_start",
	"planned_end",
	"exp_end_date",
	"context_module",
	"context_doctype",
	"context_record",
)


@frappe.whitelist(methods=["POST"])
def quick_add_task(
	subject,
	project,
	assignee=None,
	exp_end_date=None,
	planned_date=None,
	task_type=None,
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

	task = frappe.get_doc(
		doctype="Task",
		subject=subject,
		project=project,
		exp_end_date=exp_end_date or None,
		planned_date=planned_date or None,
		task_type=task_type or None,
		description=description or None,
	)
	if planned_start:
		start, end = _slot(planned_start, planned_end)
		task.update({"planned_start": start, "planned_end": end, "planned_date": start.date()})
	for label in frappe.parse_json(checklist) or []:
		label = str(label).strip()
		if label:
			task.append("checklist_items", {"label": label})
	task.insert()

	if assignee:
		_assign(task, assignee)
	return _card(task.name)


@frappe.whitelist(methods=["POST"])
def assign_task(task_name, assignee=None):
	assert_internal()
	task = frappe.get_doc("Task", task_name)
	if not frappe.has_permission("Task", "write", task):
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	if assignee and not frappe.db.get_value("User", assignee, "enabled"):
		frappe.throw(_("{0} isn't an active user.").format(assignee))

	_assign(task, assignee)
	return _card(task.name)


@frappe.whitelist(methods=["POST"])
def assign_and_schedule(task_name, assignee, planned_start, planned_end):
	"""Give a task to someone for a specific time slot — the resource view's single move."""
	assert_internal()
	task = frappe.get_doc("Task", task_name)
	if not frappe.has_permission("Task", "write", task):
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	start, end = _slot(planned_start, planned_end)
	if not frappe.db.get_value("User", assignee, "enabled"):
		frappe.throw(_("{0} isn't an active user.").format(assignee))

	_assign(task, assignee)
	task.reload()
	task.update({"planned_start": start, "planned_end": end, "planned_date": start.date()})
	task.save()
	return _card(task.name)


@frappe.whitelist(methods=["POST"])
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
	if fields.get("planned_start"):
		task.planned_date = get_datetime(fields["planned_start"]).date()
	task.save()
	return _card(task.name)


@frappe.whitelist(methods=["POST"])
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
def toggle_checklist_item(task_name, row_name, is_complete):
	task = _writable_task(task_name)
	row = next((row for row in task.checklist_items if row.name == row_name), None)
	if not row:
		frappe.throw(_("That checklist item no longer exists."))
	row.is_complete = 1 if frappe.parse_json(is_complete) else 0
	task.save()
	return _checklist(task)


@frappe.whitelist()
def get_task_detail(task_name):
	task = frappe.get_doc("Task", task_name)
	assert_can_read_task(task)
	internal = is_internal()

	card = _card(task.name)
	if not internal:
		card.pop("last_rejection_reason", None)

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
	people = users_info({row.actor for row in cycle_log} | {row.comment_email for row in comments})
	for row in cycle_log:
		row.actor_info = people.get(row.actor)
	for row in comments:
		row.author = people.get(row.comment_email)

	return {
		"task": {**card, "description": task.description},
		"checklist": _checklist(task),
		"cycle_log": cycle_log,
		"comments": comments,
		"attachments": _attachments(task.name) if internal else [],
		"uat": _latest_uat_entry(task.name),
		"transitions": allowed_transitions(task) if internal else [],
		"can_edit": internal and bool(frappe.has_permission("Task", "write", task)),
		"is_internal": internal,
		"context_record_visible": _context_record_visible(task),
	}


@frappe.whitelist(methods=["POST"])
def add_comment(task_name, content):
	task = frappe.get_doc("Task", task_name)
	assert_can_read_task(task)
	content = sanitize_html(content or "")
	if not frappe.utils.strip_html(content).strip():
		frappe.throw(_("Write something before posting."))
	notify_comment(task, content)
	comment = task.add_comment("Comment", content, comment_email=frappe.session.user)
	return {"name": comment.name}


def _assign(task, assignee):
	current = frappe.get_all(
		"ToDo",
		filters={"reference_type": "Task", "reference_name": task.name, "status": "Open"},
		pluck="allocated_to",
	)
	for user in current:
		if user != assignee:
			assign_to._remove("Task", task.name, user, ignore_permissions=True)
	if assignee and assignee not in current:
		assign_to._add({"assign_to": [assignee], "doctype": "Task", "name": task.name}, ignore_permissions=True)

	task.reload()
	# Assigning is what makes a new task workable, so it also moves the task out
	# of "Created" — without this a task would sit in To Do with no legal move.
	if assignee and task.cycle_status == "Created":
		apply_transition(task, "Assigned", actor_role=actor_role_for(task))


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


