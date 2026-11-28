"""The day, turned into a timesheet.

My Day is the record of what someone did: the blocks they dragged around are the
actual hours, not a plan kept separately. Submitting the day writes one ERPNext
Timesheet for that person and that date — one row per block, whether the block
carries a task or is time that belongs to none.
"""

import frappe
from frappe import _
from frappe.utils import flt, get_datetime, getdate, time_diff_in_hours

from ob_projects.api.access import assert_internal
from ob_projects.api.concurrency import retry_on_conflict
from ob_projects.api.costing import billing_rate, cost_rate

# Only a task our own lifecycle has finished counts as completed on the timesheet:
# ERPNext closes every assignment on a task it marks Completed, which would take
# the task off everyone's board.
FINISHED_STATUSES = ("Closed",)


@frappe.whitelist()
def get_day(date):
	"""What the day would submit as, and whether it already has."""
	assert_internal()
	user = frappe.session.user
	day = getdate(date)
	rows = _rows_for(user, day)
	return {
		"date": str(day),
		"employee": _employee(user, required=False),
		"default_activity_type": _default_activity_type(),
		"activity_types": frappe.get_all("Activity Type", filters={"disabled": 0}, pluck="name", order_by="name asc"),
		"rows": rows,
		"total_hours": round(sum(row["hours"] for row in rows), 2),
		"timesheet": _timesheet_for(user, day),
	}


@frappe.whitelist(methods=["POST"])
@retry_on_conflict
def submit_day(date, note=None):
	"""Create and submit the day's timesheet. One per person per day; a day that
	already has one is corrected in Desk."""
	assert_internal()
	submit_day_for(frappe.session.user, getdate(date), note=note)
	return get_day(str(getdate(date)))


def submit_day_for(user, day, note=None, auto=False):
	"""Write and submit `user`'s timesheet for `day`. With `auto`, the noon job is
	submitting for someone who did not: rows missing an activity type take the
	default, and the sheet is marked so the streak does not count it."""
	existing = _timesheet_for(user, day)
	if existing:
		frappe.throw(_("This day was already submitted as {0}. Change it in Desk.").format(existing["name"]))

	employee = _employee(user, required=True)
	rows = _rows_for(user, day)
	if not rows:
		frappe.throw(_("There's nothing on this day to submit."))
	if auto:
		for row in rows:
			row["activity_type"] = row["activity_type"] or _default_activity_type()
	missing = [row["title"] for row in rows if not row["activity_type"]]
	if missing:
		frappe.throw(
			_("These need an activity type before the day can go in: {0}").format(", ".join(missing[:5]))
		)

	cost = cost_rate(user, day)
	timesheet = frappe.new_doc("Timesheet")
	timesheet.update(
		{
			"employee": employee["name"],
			"company": employee["company"],
			"user": user,
			"note": note or None,
			"ob_auto_submitted": 1 if auto else 0,
		}
	)
	for row in rows:
		timesheet.append(
			"time_logs",
			{
				"activity_type": row["activity_type"],
				"from_time": row["from_time"],
				"to_time": row["to_time"],
				"hours": row["hours"],
				"expected_hours": row["expected_hours"],
				"project": row["project"],
				"task": row["task"],
				"description": row["title"],
				"is_billable": 1 if row["is_billable"] else 0,
				"completed": 1 if row["completed"] else 0,
				# Rates are read now and frozen here: a raise or a re-negotiation
				# never rewrites hours that have already gone in.
				"costing_rate": cost,
				"billing_rate": billing_rate(row["project"]) if row["is_billable"] else 0,
			},
		)
	# The noon job writes someone else's timesheet, which their own permissions
	# would allow but the job's session would not.
	timesheet.flags.ignore_permissions = auto
	timesheet.insert()
	timesheet.submit()

	frappe.db.set_value(
		"OB Time Entry", {"name": ["in", [row["block"] for row in rows]]}, "timesheet", timesheet.name
	)
	return timesheet


def activity_type_for(task):
	"""The task's own override, else its type's mapping, else the default."""
	if task and task.get("ob_activity_type"):
		return task["ob_activity_type"]
	settings = frappe.get_cached_doc("OB Projects Settings")
	for row in settings.activity_type_map:
		if task and row.task_type == task.get("task_type"):
			return row.activity_type
	return _default_activity_type()


def _default_activity_type():
	return frappe.get_cached_value("OB Projects Settings", "OB Projects Settings", "default_activity_type")


def _rows_for(user, day):
	"""Every block on the person's day, in the shape a Timesheet Detail row needs."""
	from ob_projects.api.blocks import blocks_for

	return [_block_row(block) for block in blocks_for([user], day, day)]


def _block_row(block):
	task = (
		frappe.db.get_value(
			"Task",
			block.task,
			["task_type", "ob_activity_type", "cycle_status", "task_size"],
			as_dict=True,
		)
		if block.task
		else None
	)
	size_minutes = frappe.db.get_value("Task Size", task.task_size, "minutes") if task and task.task_size else 0
	customer = frappe.db.get_value("Project", block.project, "customer") if block.project else None
	return {
		"kind": "task" if block.task else "entry",
		"block": block.name,
		"task": block.task,
		"title": block.title,
		"project": block.project,
		"project_name": block.project_name,
		"from_time": str(block.from_time),
		"to_time": str(block.to_time),
		"hours": _hours(block.from_time, block.to_time),
		"expected_hours": flt(size_minutes) / 60,
		"activity_type": block.activity_type or activity_type_for(task),
		"is_billable": bool(customer),
		"completed": bool(task and task.cycle_status in FINISHED_STATUSES),
		"cycle_status": task.cycle_status if task else None,
	}


def _timesheet_for(user, day):
	rows = frappe.get_all(
		"Timesheet",
		filters={"user": user, "start_date": day, "docstatus": ["<", 2]},
		fields=["name", "status", "total_hours", "docstatus", "ob_auto_submitted"],
		limit=1,
	)
	return rows[0] if rows else None


def _employee(user, required=False):
	rows = frappe.get_all(
		"Employee",
		filters={"user_id": user, "status": "Active"},
		fields=["name", "employee_name", "company"],
		limit=1,
	)
	if rows:
		return rows[0]
	if required:
		frappe.throw(_("You need an Employee record before you can submit a timesheet."))
	return None


def _hours(start, end):
	return round(flt(time_diff_in_hours(get_datetime(end), get_datetime(start))), 4)
