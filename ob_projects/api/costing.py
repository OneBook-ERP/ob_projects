"""What an hour costs, and what an hour is worth.

Cost comes from HR: a person's Salary Structure Assignment says what they are
paid and from when, so their hourly cost is that pay divided by the working
hours of the period it covers, times whatever overhead the company carries.
Value comes from the sale: a project is agreed as a price for a number of
hours, so an hour of it is worth the one divided by the other.

Both are read at the moment a day is submitted and written onto the timesheet
row, which is how ERPNext's own costing, billing and margin then work. A raise
or a re-negotiation never rewrites what is already booked.
"""

import frappe
from frappe.utils import add_days, cint, flt, get_first_day, get_last_day, getdate

HOURS_IN_PERIOD = {
	"Daily": 1,
	"Weekly": 1,
	"Fortnightly": 2,
	"Bimonthly": 0.5,
	"Monthly": 1,
}


def settings():
	return frappe.get_cached_doc("OB Projects Settings")


def working_days(start, end):
	"""Days people are expected to work between two dates, inclusive."""
	per_week = cint(settings().working_days_per_week) or 6
	days = 0
	day = getdate(start)
	while day <= getdate(end):
		if day.weekday() < per_week:
			days += 1
		day = add_days(day, 1)
	return days


def cost_rate(user, date):
	"""What an hour of this person's time costs on this date, overhead included."""
	employee = frappe.db.get_value("Employee", {"user_id": user, "status": "Active"}, "name")
	if not employee:
		return 0.0

	assignment = frappe.get_all(
		"Salary Structure Assignment",
		filters={"employee": employee, "docstatus": 1, "from_date": ["<=", getdate(date)]},
		fields=["base", "salary_structure"],
		order_by="from_date desc",
		limit=1,
	)
	if not assignment or not flt(assignment[0].base):
		return 0.0

	hours = _period_hours(assignment[0].salary_structure, date)
	if not hours:
		return 0.0
	multiplier = flt(settings().overhead_multiplier) or 1
	return round(flt(assignment[0].base) / hours * multiplier, 2)


def billing_rate(project):
	"""What an hour of this project is worth to the business."""
	if not project:
		return 0.0
	agreed = frappe.db.get_value("Project", project, ["agreed_hours", "contract_value"], as_dict=True)
	if not agreed or not flt(agreed.agreed_hours) or not flt(agreed.contract_value):
		return 0.0
	return round(flt(agreed.contract_value) / flt(agreed.agreed_hours), 2)


def _period_hours(salary_structure, date):
	"""The working hours the pay in that assignment is meant to cover."""
	frequency = frappe.db.get_value("Salary Structure", salary_structure, "payroll_frequency") or "Monthly"
	capacity = flt(settings().capacity_hours) or 8
	day = getdate(date)

	if frequency == "Daily":
		return capacity
	if frequency in ("Weekly", "Fortnightly"):
		weeks = HOURS_IN_PERIOD[frequency]
		start = add_days(day, -day.weekday())
		return working_days(start, add_days(start, 7 * weeks - 1)) * capacity

	# Monthly and bimonthly both hang off the month the work happened in.
	days = working_days(get_first_day(day), get_last_day(day))
	return days * capacity * HOURS_IN_PERIOD.get(frequency, 1)
