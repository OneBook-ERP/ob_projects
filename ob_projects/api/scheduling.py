import frappe
from frappe.utils import get_datetime

from ob_projects.api.concurrency import retry_on_conflict


def _set_schedule(task_name, planned_start, planned_end):
	if not frappe.has_permission("Task", "write", task_name):
		frappe.throw("Not permitted", frappe.PermissionError)

	try:
		start = get_datetime(planned_start)
	except Exception:
		# Catch any exception from get_datetime (ValueError, ParserError, etc.)
		start = None

	if not start:
		frappe.throw("A valid planned start is required", frappe.ValidationError)

	task = frappe.get_doc("Task", task_name)
	task.planned_start = planned_start
	task.planned_end = planned_end
	task.planned_date = start.date()
	task.save(ignore_permissions=True)
	return {
		"planned_start": task.planned_start,
		"planned_end": task.planned_end,
		"planned_date": task.planned_date,
	}


@frappe.whitelist(methods=["POST"])
@retry_on_conflict
def schedule_task(task_name, planned_start, planned_end):
	return _set_schedule(task_name, planned_start, planned_end)


@frappe.whitelist(methods=["POST"])
@retry_on_conflict
def reschedule_task(task_name, planned_start, planned_end):
	return _set_schedule(task_name, planned_start, planned_end)
