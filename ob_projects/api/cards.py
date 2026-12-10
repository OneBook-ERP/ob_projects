"""Task rows shaped for the board: one query per related table, never per task."""

import frappe
from frappe.query_builder.functions import Count, Sum

TASK_CARD_FIELDS = [
	"name",
	"subject",
	"project",
	"project_owner",
	"cycle_status",
	"bounce_count",
	"needs_clarification",
	"clarification_question",
	"clarification_requested_by",
	"last_rejection_reason",
	"priority",
	"task_size",
	"exp_end_date",
	"planned_date",
	"planned_start",
	"planned_end",
	"task_type",
	"ob_work_nature",
	"parent_task",
	"is_group",
	"ob_module",
	"ob_team",
	"ob_activity_type",
	"context_module",
	"context_doctype",
	"context_record",
	"modified",
	"creation",
]

# Matches VOICE_NOTE_PREFIX in frontend/src/design/voice.js.
VOICE_NOTE_PREFIX = "voice-note-"


def get_task_cards(filters, order_by="modified desc", limit=None):
	rows = frappe.get_all(
		"Task", filters=filters, fields=TASK_CARD_FIELDS, order_by=order_by, limit=limit
	)
	return enrich_tasks(rows)


def enrich_tasks(rows):
	if not rows:
		return rows

	names = [row.name for row in rows]
	projects = _projects_by_name({row.project for row in rows if row.project})
	assignees = assignees_by_task(names)
	checklist = _checklist_counts(names)
	comments = _count_by_reference(
		"Comment", "reference_name", names, {"reference_doctype": "Task", "comment_type": "Comment"}
	)
	files = _count_by_reference("File", "attached_to_name", names, {"attached_to_doctype": "Task"})
	voice_notes = _voice_note_counts(names)
	size_minutes = dict(frappe.get_all("Task Size", fields=["name", "minutes"], as_list=True))
	parts = _part_counts(names)

	for row in rows:
		project = projects.get(row.project) or {}
		row.project_name = project.get("project_name")
		row.customer = project.get("customer")
		row.customer_name = project.get("customer_name")
		row.customer_short_name = project.get("customer_short_name")
		row.delivery_stage = project.get("delivery_stage")
		row.assignees = assignees.get(row.name, [])
		row.checklist_total, row.checklist_done = checklist.get(row.name, (0, 0))
		row.comment_count = comments.get(row.name, 0)
		row.attachment_count = files.get(row.name, 0)
		row.voice_note_count = voice_notes.get(row.name, 0)
		row.size_minutes = size_minutes.get(row.task_size)
		row.parts_total, row.parts_done = parts.get(row.name, (0, 0))
	return rows


def assignees_by_task(task_names):
	todos = frappe.get_all(
		"ToDo",
		filters={"reference_type": "Task", "reference_name": ["in", task_names], "status": "Open"},
		fields=["reference_name", "allocated_to"],
		order_by="creation asc",
	)
	people = users_info({todo.allocated_to for todo in todos})
	by_task = {}
	for todo in todos:
		by_task.setdefault(todo.reference_name, []).append(people.get(todo.allocated_to))
	return by_task


def users_info(users):
	users = [user for user in users if user]
	if not users:
		return {}
	rows = frappe.get_all(
		"User", filters={"name": ["in", users]}, fields=["name", "full_name", "user_image"]
	)
	info = {user: {"user": user, "full_name": user, "user_image": None} for user in users}
	for row in rows:
		info[row.name] = {"user": row.name, "full_name": row.full_name or row.name, "user_image": row.user_image}
	return info


def _projects_by_name(project_names):
	if not project_names:
		return {}
	projects = frappe.get_all(
		"Project",
		filters={"name": ["in", list(project_names)]},
		fields=["name", "project_name", "customer", "delivery_stage"],
	)
	customers = {
		row.name: row
		for row in frappe.get_all(
			"Customer",
			filters={"name": ["in", [p.customer for p in projects if p.customer]]},
			fields=["name", "customer_name", "short_name"],
		)
	}
	result = {}
	for project in projects:
		customer = customers.get(project.customer) or {}
		project.customer_name = customer.get("customer_name")
		project.customer_short_name = customer.get("short_name")
		result[project.name] = project
	return result


def _part_counts(task_names):
	"""How many parts a split task has, and how many are finished."""
	task = frappe.qb.DocType("Task")
	rows = (
		frappe.qb.from_(task)
		.select(task.parent_task, task.cycle_status, Count("*"))
		.where(task.parent_task.isin(task_names))
		.groupby(task.parent_task, task.cycle_status)
	).run()
	counts = {}
	for parent, status, count in rows:
		total, done = counts.get(parent, (0, 0))
		counts[parent] = (total + count, done + (count if status == "Closed" else 0))
	return counts


def _checklist_counts(task_names):
	item = frappe.qb.DocType("Task Checklist Item")
	rows = (
		frappe.qb.from_(item)
		.select(item.parent, Count("*"), Sum(item.is_complete))
		.where(item.parenttype == "Task")
		.where(item.parent.isin(task_names))
		.groupby(item.parent)
	).run()
	return {parent: (int(total), int(done or 0)) for parent, total, done in rows}


def _voice_note_counts(task_names):
	"""Voice notes are files the recorder names with VOICE_NOTE_PREFIX; the name
	is the only mark, since a recording is stored like any other attachment."""
	table = frappe.qb.DocType("File")
	return dict(
		frappe.qb.from_(table)
		.select(table.attached_to_name, Count("*"))
		.where(table.attached_to_name.isin(task_names))
		.where(table.attached_to_doctype == "Task")
		.where(table.file_name.like(f"{VOICE_NOTE_PREFIX}%"))
		.groupby(table.attached_to_name)
		.run()
	)


def _count_by_reference(doctype, name_field, task_names, conditions):
	table = frappe.qb.DocType(doctype)
	query = frappe.qb.from_(table).select(table[name_field], Count("*")).where(table[name_field].isin(task_names))
	for field, value in conditions.items():
		query = query.where(table[field] == value)
	return dict(query.groupby(table[name_field]).run())
