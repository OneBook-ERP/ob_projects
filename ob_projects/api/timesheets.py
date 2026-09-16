"""The day, turned into a timesheet.

My Day is the record of what someone did: the blocks they dragged around are the
actual hours, not a plan kept separately. Submitting the day writes one ERPNext
Timesheet for that person and that date — one row per block, plus the time they
logged against no task at all.
"""

import frappe
from frappe import _
from frappe.utils import flt, get_datetime, getdate, time_diff_in_hours

from ob_projects.api.access import assert_internal
from ob_projects.api.cards import get_task_cards
from ob_projects.api.concurrency import retry_on_conflict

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
	timesheet = _timesheet_for(user, day)
	rows = _rows_for(user, day)
	return {
		"date": str(day),
		"employee": _employee(user, required=False),
		"default_activity_type": _default_activity_type(),
		"activity_types": frappe.get_all("Activity Type", filters={"disabled": 0}, pluck="name", order_by="name asc"),
		"rows": rows,
		"total_hours": round(sum(row["hours"] for row in rows), 2),
		"timesheet": timesheet,
		"entries": _time_entries(user, day),
	}


@frappe.whitelist(methods=["POST"])
@retry_on_conflict
def submit_day(date, note=None):
	"""Create and submit the day's timesheet. One per person per day; a day that
	already has one is corrected in Desk."""
	assert_internal()
	user = frappe.session.user
	day = getdate(date)

	existing = _timesheet_for(user, day)
	if existing:
		frappe.throw(_("This day was already submitted as {0}. Change it in Desk.").format(existing["name"]))

	employee = _employee(user, required=True)
	rows = _rows_for(user, day)
	if not rows:
		frappe.throw(_("There's nothing on this day to submit."))
	missing = [row["title"] for row in rows if not row["activity_type"]]
	if missing:
		frappe.throw(
			_("These need an activity type before the day can go in: {0}").format(", ".join(missing[:5]))
		)

	timesheet = frappe.new_doc("Timesheet")
	timesheet.update(
		{
			"employee": employee["name"],
			"company": employee["company"],
			"user": user,
			"note": note or None,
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
			},
		)
	timesheet.insert()
	timesheet.submit()

	entry_names = [row["entry"] for row in rows if row["entry"]]
	if entry_names:
		frappe.db.set_value("OB Time Entry", {"name": ["in", entry_names]}, "timesheet", timesheet.name)
	return get_day(str(day))


@frappe.whitelist(methods=["POST"])
def save_time_entry(title, from_time, to_time, activity_type=None, name=None):
	"""Time against no task: standup, admin, an interview."""
	assert_internal()
	entry = frappe.get_doc("OB Time Entry", name) if name else frappe.new_doc("OB Time Entry")
	if name and entry.user != frappe.session.user:
		frappe.throw(_("That time belongs to someone else."), frappe.PermissionError)
	if entry.timesheet:
		frappe.throw(_("This time is already on a submitted timesheet. Change it in Desk."))
	entry.update(
		{
			"title": title,
			"user": frappe.session.user,
			"from_time": from_time,
			"to_time": to_time,
			"activity_type": activity_type or _default_activity_type(),
		}
	)
	entry.save()
	return get_day(str(getdate(entry.from_time)))


@frappe.whitelist(methods=["POST"])
def delete_time_entry(name):
	assert_internal()
	entry = frappe.get_doc("OB Time Entry", name)
	if entry.user != frappe.session.user:
		frappe.throw(_("That time belongs to someone else."), frappe.PermissionError)
	if entry.timesheet:
		frappe.throw(_("This time is already on a submitted timesheet. Change it in Desk."))
	day = str(entry.entry_date)
	entry.delete()
	return get_day(day)


def activity_type_for(task):
	"""The task's own override, else its type's mapping, else the default."""
	if task.get("ob_activity_type"):
		return task["ob_activity_type"]
	settings = frappe.get_cached_doc("OB Projects Settings")
	for row in settings.activity_type_map:
		if row.task_type == task.get("task_type"):
			return row.activity_type
	return _default_activity_type()


def _default_activity_type():
	return frappe.get_cached_value("OB Projects Settings", "OB Projects Settings", "default_activity_type")


def _rows_for(user, day):
	"""Every block on the person's day — their scheduled tasks and their own time
	entries — in the shape a Timesheet Detail row needs."""
	rows = [_task_row(task) for task in _scheduled_tasks(user, day)]
	rows += [_entry_row(entry) for entry in _time_entries(user, day)]
	return sorted(rows, key=lambda row: row["from_time"])


def _scheduled_tasks(user, day):
	# Closed assignments count too: finishing a task closes its ToDo, and the
	# hours spent on it that day still belong on the timesheet.
	task_names = frappe.get_all(
		"ToDo",
		filters={"reference_type": "Task", "allocated_to": user, "status": ["!=", "Cancelled"]},
		pluck="reference_name",
	)
	if not task_names:
		return []
	return get_task_cards(
		[
			["name", "in", task_names],
			["planned_date", "=", day],
			["planned_start", "is", "set"],
			["planned_end", "is", "set"],
		],
		order_by="planned_start asc",
	)


def _task_row(task):
	return {
		"kind": "task",
		"task": task.name,
		"entry": None,
		"title": task.subject,
		"project": task.project,
		"project_name": task.project_name,
		"from_time": str(task.planned_start),
		"to_time": str(task.planned_end),
		"hours": _hours(task.planned_start, task.planned_end),
		"expected_hours": flt(task.size_minutes or 0) / 60,
		"activity_type": activity_type_for(task),
		"is_billable": bool(task.customer),
		"completed": task.cycle_status in FINISHED_STATUSES,
		"cycle_status": task.cycle_status,
	}


def _entry_row(entry):
	return {
		"kind": "entry",
		"task": None,
		"entry": entry["name"],
		"title": entry["title"],
		"project": None,
		"project_name": None,
		"from_time": str(entry["from_time"]),
		"to_time": str(entry["to_time"]),
		"hours": _hours(entry["from_time"], entry["to_time"]),
		"expected_hours": 0,
		"activity_type": entry["activity_type"] or _default_activity_type(),
		"is_billable": False,
		"completed": False,
		"cycle_status": None,
	}


def _time_entries(user, day):
	return frappe.get_all(
		"OB Time Entry",
		filters={"user": user, "entry_date": day},
		fields=["name", "title", "from_time", "to_time", "activity_type", "timesheet"],
		order_by="from_time asc",
	)


def _timesheet_for(user, day):
	rows = frappe.get_all(
		"Timesheet",
		filters={"user": user, "start_date": day, "docstatus": ["<", 2]},
		fields=["name", "status", "total_hours", "docstatus"],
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
