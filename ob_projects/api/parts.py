"""Splitting a task into one part per person.

Three people on one task is three pieces of work with one thing to review. A
split turns the task into the umbrella and gives each person a part of their
own: the parts are what gets scheduled, worked and logged, and the umbrella is
what the owner reviews and the client sees, once.
"""

import frappe
from frappe import _
from frappe.desk.form import assign_to
from frappe.utils import flt, time_diff_in_hours

from ob_projects.api.access import assert_internal
from ob_projects.api.cards import users_info
from ob_projects.api.concurrency import retry_on_conflict

# What a part inherits from the task it came from.
INHERITED_FIELDS = ("project", "task_type", "ob_work_nature", "ob_module", "task_size", "priority", "exp_end_date")
OPEN_PART_STATUSES = ("Created", "Assigned", "In Progress")


@frappe.whitelist(methods=["POST"])
@retry_on_conflict
def split_task(task_name, users=None):
	"""Give each assignee a part of their own. The task keeps the review."""
	assert_internal()
	task = _writable_task(task_name)
	if task.parent_task:
		frappe.throw(_("This is already a part of {0}.").format(task.parent_task))
	if get_parts(task_name):
		frappe.throw(_("This task is already split. Add a part instead."))

	people = frappe.parse_json(users) if users else _assignees(task_name)
	if not people:
		frappe.throw(_("Put someone on the task before splitting it."))

	task.is_group = 1
	task.save(ignore_permissions=True)
	for user in people:
		_create_part(task, user)
	# The work now belongs to the parts; the umbrella is nobody's to do.
	for user in _assignees(task_name):
		assign_to.remove("Task", task_name, user)
	return get_parts(task_name)


@frappe.whitelist(methods=["POST"])
@retry_on_conflict
def add_part(task_name, user):
	"""Another person joins work that is already split."""
	assert_internal()
	task = _writable_task(task_name)
	if not task.is_group:
		frappe.throw(_("Split the task first."))
	if frappe.db.exists("Task", {"parent_task": task_name, "_assign": ["like", f"%{user}%"]}):
		frappe.throw(_("{0} already has a part of this.").format(user))
	_create_part(task, user)
	return get_parts(task_name)


@frappe.whitelist(methods=["POST"])
@retry_on_conflict
def remove_part(name):
	"""Drop a part nobody has worked on."""
	assert_internal()
	part = frappe.get_doc("Task", name)
	if not part.parent_task:
		frappe.throw(_("That isn't a part of anything."))
	if frappe.db.exists("OB Time Entry", {"task": name}):
		frappe.throw(_("There is time logged against this part. Close it instead."))
	parent = part.parent_task
	# A part adds itself to the umbrella's dependencies, which would block the delete.
	umbrella = frappe.get_doc("Task", parent)
	remaining = [row for row in umbrella.depends_on if row.task != name]
	if len(remaining) != len(umbrella.depends_on):
		umbrella.set("depends_on", remaining)
		umbrella.save(ignore_permissions=True)
	frappe.delete_doc("Task", name, ignore_permissions=True)
	return get_parts(parent)


@frappe.whitelist()
def get_parts(task_name):
	"""Each part, who has it, where it has got to, and the hours booked so far."""
	parts = frappe.get_all(
		"Task",
		filters={"parent_task": task_name},
		fields=["name", "subject", "cycle_status", "task_size", "actual_time"],
		order_by="creation asc",
	)
	if not parts:
		return []

	names = [part.name for part in parts]
	owners = {}
	for todo in frappe.get_all(
		"ToDo",
		filters={"reference_type": "Task", "reference_name": ["in", names], "status": "Open"},
		fields=["reference_name", "allocated_to"],
	):
		owners.setdefault(todo.reference_name, []).append(todo.allocated_to)
	booked = {}
	for block in frappe.get_all(
		"OB Time Entry", filters={"task": ["in", names]}, fields=["task", "from_time", "to_time"]
	):
		booked[block.task] = booked.get(block.task, 0) + time_diff_in_hours(block.to_time, block.from_time) * 60
	people = users_info({user for users in owners.values() for user in users})
	for part in parts:
		part.assignees = [people.get(user) for user in owners.get(part.name, [])]
		part.booked_minutes = round(flt(booked.get(part.name) or 0))
		part.is_open = part.cycle_status in OPEN_PART_STATUSES
	return parts


def open_parts(task_name):
	return [part for part in get_parts(task_name) if part.is_open]


def is_part(task):
	return bool(task.get("parent_task"))


def _create_part(task, user):
	part = frappe.get_doc(
		doctype="Task",
		subject=f"{task.subject} — {frappe.utils.get_fullname(user)}",
		parent_task=task.name,
		cycle_status="Assigned",
		**{field: task.get(field) for field in INHERITED_FIELDS},
	)
	part.insert(ignore_permissions=True)
	assign_to.add({"assign_to": [user], "doctype": "Task", "name": part.name, "description": part.subject})
	return part


def _assignees(task_name):
	return frappe.get_all(
		"ToDo",
		filters={"reference_type": "Task", "reference_name": task_name, "status": "Open"},
		pluck="allocated_to",
	)


def _writable_task(task_name):
	task = frappe.get_doc("Task", task_name)
	if not frappe.has_permission("Task", "write", task):
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	return task
