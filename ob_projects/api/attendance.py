"""Who is in: attendance for a day, a week or a month, from Frappe HR's records.

Check-ins say who came and whether they left, approved leave says who is off,
and the employee's holiday list says who was never expected. Being late needs
an agreed start time per person, so it is left out until that is settled.
"""

import frappe
from frappe import _
from frappe.utils import add_days, date_diff, get_datetime, getdate, time_diff_in_hours, today

from ob_projects.api.access import assert_internal
from ob_projects.api.settings import can_manage
from ob_projects.api.teams import members_of

HR_ROLES = {"HR Manager", "HR User"}
# The order a morning glance wants: who is missing first, the routine last.
STATUS_ORDER = ["not_in", "absent", "not_checked_out", "in", "present", "on_leave", "holiday", "upcoming"]
# A month at most: the grid is read on screen, not exported.
MAX_DAYS = 31
BUCKET = {
	"not_in": "absent",
	"absent": "absent",
	"not_checked_out": "present",
	"in": "present",
	"present": "present",
	"on_leave": "on_leave",
	"holiday": "holiday",
	"upcoming": None,
}


def can_see_attendance():
	return can_manage() or bool(HR_ROLES & set(frappe.get_roles()))


@frappe.whitelist()
def get_attendance(date=None, team=None):
	"""One day, person by person, with their punches."""
	_assert_can_see()
	day = getdate(date or today())
	employees = _employees(team)
	records = Records(employees, day, day)
	rows = [records.row(employee, day) for employee in employees]
	rows.sort(key=lambda row: (STATUS_ORDER.index(row["status"]), row["employee_name"] or ""))
	return {"date": str(day), "rows": rows, "counts": _counts(rows)}


@frappe.whitelist()
def get_attendance_range(start, end, team=None):
	"""A week or a month as a grid: a status per person per day, and their totals."""
	_assert_can_see()
	start, end = getdate(start), getdate(end)
	if end < start or date_diff(end, start) >= MAX_DAYS:
		frappe.throw(_("Pick a range of up to {0} days.").format(MAX_DAYS))
	days = [add_days(start, offset) for offset in range(date_diff(end, start) + 1)]
	employees = _employees(team)
	records = Records(employees, start, end)

	people = []
	for employee in employees:
		cells = [records.row(employee, day) for day in days]
		people.append(
			{
				"employee": employee.name,
				"employee_name": employee.employee_name,
				"user": employee.user_id,
				"image": employee.image,
				"days": {str(day): _cell(cell) for day, cell in zip(days, cells)},
				"totals": _totals(cells),
			}
		)
	return {"start": str(start), "end": str(end), "days": [str(day) for day in days], "people": people}


class Records:
	"""Everything Frappe HR holds for these people over these days, read once."""

	def __init__(self, employees, start, end):
		names = [employee.name for employee in employees]
		self.punches = _punches(names, start, end)
		self.leaves = _leaves(names, start, end)
		self.marked = _marked(names, start, end)
		self.holidays = _holidays(names, start, end)

	def row(self, employee, day):
		punches = self.punches.get((employee.name, day), [])
		leave = self._leave_on(employee.name, day)
		marked = self.marked.get((employee.name, day))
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
		elif (employee.name, day) in self.holidays:
			row["status"] = "holiday"
		elif marked in ("Present", "Work From Home", "Half Day"):
			# Marked by HR without a punch: a forgotten check-in, corrected by hand.
			row["status"] = "present"
		elif marked == "Absent" or day < getdate(today()):
			row["status"] = "absent"
		elif day == getdate(today()):
			row["status"] = "not_in"
		else:
			row["status"] = "upcoming"
		return row

	def _leave_on(self, employee, day):
		for leave in self.leaves.get(employee, []):
			if getdate(leave.from_date) <= day <= getdate(leave.to_date):
				# A half day is half only on its own date; the rest of a longer leave is whole.
				half = leave.half_day and (
					getdate(leave.half_day_date) == day if leave.half_day_date else leave.from_date == leave.to_date
				)
				return frappe._dict(leave_type=leave.leave_type, half_day=bool(half))
		return None


def _assert_can_see():
	assert_internal()
	if not can_see_attendance():
		frappe.throw(_("Attendance is for managers and HR."), frappe.PermissionError)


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
		bucket = BUCKET[row["status"]]
		if bucket:
			counts[bucket] += 1
		if row["status"] == "not_checked_out":
			counts["not_checked_out"] += 1
	return counts


def _totals(cells):
	"""Days per kind, with a half-day leave counted as half, and hours worked."""
	totals = _counts(cells)
	totals["on_leave"] = sum(
		(0.5 if cell["half_day"] else 1) for cell in cells if cell["leave_type"] and cell["status"] in ("on_leave", "present", "in", "not_checked_out")
	)
	totals["hours"] = round(sum(cell["hours"] or 0 for cell in cells), 2)
	return totals


def _cell(row):
	return {key: row[key] for key in ("status", "hours", "half_day", "leave_type", "first_in", "last_out")}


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


def _punches(employees, start, end):
	rows = frappe.get_all(
		"Employee Checkin",
		filters={
			"employee": ["in", employees or [""]],
			"time": ["between", [f"{start} 00:00:00", f"{end} 23:59:59"]],
		},
		fields=["employee", "time", "log_type"],
		order_by="time asc",
	)
	punches = {}
	for row in rows:
		row.time = get_datetime(row.time)
		punches.setdefault((row.employee, row.time.date()), []).append(row)
	return punches


def _leaves(employees, start, end):
	leaves = {}
	for row in frappe.get_all(
		"Leave Application",
		filters={
			"employee": ["in", employees or [""]],
			"status": "Approved",
			"docstatus": 1,
			"from_date": ["<=", end],
			"to_date": [">=", start],
		},
		fields=["employee", "leave_type", "half_day", "half_day_date", "from_date", "to_date"],
	):
		leaves.setdefault(row.employee, []).append(row)
	return leaves


def _marked(employees, start, end):
	return {
		(row.employee, getdate(row.attendance_date)): row.status
		for row in frappe.get_all(
			"Attendance",
			filters={"employee": ["in", employees or [""]], "attendance_date": ["between", [start, end]], "docstatus": 1},
			fields=["employee", "attendance_date", "status"],
		)
	}


def _holidays(employees, start, end):
	"""(employee, date) pairs that are off. Frappe HR assigns a holiday list per
	person; it is resolved once per person, as it stands at the range's end."""
	from hrms.utils.holiday_list import get_holiday_list_for_employee

	lists = {}
	for employee in employees:
		holiday_list = get_holiday_list_for_employee(employee, raise_exception=False, as_on=end)
		# Without a holiday list nothing is known to be off, so every day counts.
		if holiday_list:
			lists.setdefault(holiday_list, []).append(employee)
	if not lists:
		return set()
	off = set()
	for row in frappe.get_all(
		"Holiday",
		filters={"parent": ["in", list(lists)], "holiday_date": ["between", [start, end]]},
		fields=["parent", "holiday_date"],
	):
		for employee in lists[row.parent]:
			off.add((employee, getdate(row.holiday_date)))
	return off
