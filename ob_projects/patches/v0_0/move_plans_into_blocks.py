"""The schedule used to be one slot on the task. It is now a block per person
per sitting, so every planned task becomes a block for each of its assignees."""

import frappe


def execute():
	if not frappe.db.has_column("Task", "planned_start"):
		return

	tasks = frappe.db.sql(
		"""
		select name, project, planned_start, planned_end, task_type, ob_activity_type
		from `tabTask`
		where ifnull(planned_start, '') != '' and ifnull(planned_end, '') != ''
		""",
		as_dict=True,
	)
	if not tasks:
		return

	from ob_projects.api.timesheets import activity_type_for

	assignees = {}
	for todo in frappe.get_all(
		"ToDo",
		filters={"reference_type": "Task", "reference_name": ["in", [task.name for task in tasks]], "status": "Open"},
		fields=["reference_name", "allocated_to"],
	):
		assignees.setdefault(todo.reference_name, []).append(todo.allocated_to)

	for task in tasks:
		for user in assignees.get(task.name, []):
			if frappe.db.exists("OB Time Entry", {"task": task.name, "user": user}):
				continue
			frappe.get_doc(
				doctype="OB Time Entry",
				user=user,
				task=task.name,
				project=task.project,
				from_time=task.planned_start,
				to_time=task.planned_end,
				activity_type=activity_type_for(task),
			).insert(ignore_permissions=True)
