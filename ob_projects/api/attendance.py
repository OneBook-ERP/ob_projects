"""Who is in: a day's attendance from Frappe HR's own records.

Check-ins say who came and whether they left, approved leave says who is off,
and the employee's holiday list says who was never expected. Being late needs
an agreed start time per person, so it is left out until that is settled.
"""

import frappe
from frappe import _
from frappe.utils import get_datetime, getdate, time_diff_in_hours, today

from ob_projects.api.access import assert_internal
from ob_projects.api.settings import can_manage
from ob_projects.api.teams import members_of

HR_ROLES = {"HR Manager", "HR User"}
# The order a morning glance wants: who is missing first, the routine last.
STATUS_ORDER = ["not_in", "absent", "not_checked_out", "in", "present", "on_leave", "holiday"]
BUCKET = {
	"not_in": "absent",
	"absent": "absent",
	"not_checked_out": "present",
	"in": "present",
	"present": "present",
	"on_leave": "on_leave",
	"holiday": "holiday",
}


def can_see_attendance():
	return can_manage() or bool(HR_ROLES & set(frappe.get_roles()))


@frappe.whitelist()
def get_attendance(date=None, team=None):
	assert_internal()
	if not can_see_attendance():
		frappe.throw(_("Attendance is for managers and HR."), frappe.PermissionError)

	day = getdate(date or today())
	employees = _employees(team)
	names = [employee.name for employee in employees]
	punches = _punches(names, day)
	leaves = _leaves(names, day)
	marked = _marked(names, day)

	rows = [
		_row(employee, day, punches.get(employee.name, []), leaves.get(employee.name), marked.get(employee.name))
		for employee in employees
	]
	rows.sort(key=lambda row: (STATUS_ORDER.index(row["status"]), row["employee_name"] or ""))
	return {"date": str(day), "rows": rows, "counts": _counts(rows)}


def _row(employee, day, punches, leave, marked):
	row = {
		"employee": employee.name,
		"employee_name": employee.employee_name,
		"user": employee.user_id,
		"image": employee.image,
		"first_in": None,
		"last_out": None,
		"hours": None,
		"leave_type": leave.leave_type if leave else None,
		"half_day": bool(leave and leave.half_day),
	}
	if punches:
		row.update(_presence(punches, day))
	elif leave:
		row["status"] = "on_leave"
	elif _is_holiday(employee.name, day):
		row["status"] = "holiday"
	elif marked in ("Present", "Work From Home", "Half Day"):
		# Marked by HR without a punch: a forgotten check-in, corrected by hand.
		row["status"] = "present"
	elif day < getdate(today()) or marked == "Absent":
		row["status"] = "absent"
	else:
		row["status"] = "not_in"
	return row


def _presence(punches, day):
	"""In, out, and whether the last punch closed the day."""
	ins = [punch.time for punch in punches if punch.log_type != "OUT"]
	outs = [punch.time for punch in punches if punch.log_type == "OUT"]
	last = punches[-1]
	# Untyped punches alternate in, out; an odd count leaves the person in.
	still_in = last.log_type == "IN" if last.log_type else len(punches) % 2 == 1
	first_in = ins[0] if ins else punches[0].time
	last_out = (outs[-1] if outs else punches[-1].time) if not still_in else None
	if still_in:
		status = "in" if day == getdate(today()) else "not_checked_out"
	else:
		status = "present"
	return {
		"status": status,
		"first_in": first_in,
		"last_out": last_out,
		"hours": round(time_diff_in_hours(last_out, first_in), 2) if last_out else None,
	}


def _counts(rows):
	"""Present counts everyone who came; not checked out is the part of them
	still open from an earlier day."""
	counts = {"present": 0, "not_checked_out": 0, "on_leave": 0, "absent": 0, "holiday": 0}
	for row in rows:
		counts[BUCKET[row["status"]]] += 1
		if row["status"] == "not_checked_out":
			counts["not_checked_out"] += 1
	return counts


def _employees(team):
	filters = {"status": "Active"}
	if team:
		filters["user_id"] = ["in", members_of(team) or [""]]
	return frappe.get_all(
		"Employee",
		filters=filters,
		fields=["name", "employee_name", "user_id", "image"],
		order_by="employee_name asc",
	)


def _punches(employees, day):
	rows = frappe.get_all(
		"Employee Checkin",
		filters={"employee": ["in", employees or [""]], "time": ["between", [f"{day} 00:00:00", f"{day} 23:59:59"]]},
		fields=["employee", "time", "log_type"],
		order_by="time asc",
	)
	punches = {}
	for row in rows:
		row.time = get_datetime(row.time)
		punches.setdefault(row.employee, []).append(row)
	return punches


def _leaves(employees, day):
	rows = frappe.get_all(
		"Leave Application",
		filters={
			"employee": ["in", employees or [""]],
			"status": "Approved",
			"docstatus": 1,
			"from_date": ["<=", day],
			"to_date": [">=", day],
		},
		fields=["employee", "leave_type", "half_day", "half_day_date", "from_date", "to_date"],
	)
	leaves = {}
	for row in rows:
		# A half day is half only on its own date; the rest of a longer leave is whole.
		row.half_day = row.half_day and (
			getdate(row.half_day_date) == day if row.half_day_date else row.from_date == row.to_date
		)
		leaves[row.employee] = row
	return leaves


def _marked(employees, day):
	return dict(
		frappe.get_all(
			"Attendance",
			filters={"employee": ["in", employees or [""]], "attendance_date": day, "docstatus": 1},
			fields=["employee", "status"],
			as_list=True,
		)
	)


def _is_holiday(employee, day):
	from erpnext.setup.doctype.employee.employee import is_holiday

	# Without a holiday list nothing is known to be off, so the day counts.
	return bool(is_holiday(employee, day, raise_exception=False))
