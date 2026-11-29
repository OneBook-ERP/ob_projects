"""What an hour costs, and what an hour is worth.

Cost comes from HR: a person's Salary Structure Assignment says which structure
they are paid on and from when, and the structure turns that into gross pay —
Basic, HRA, allowances. Their hourly cost is that gross divided by the working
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
	return employee_cost_rate(employee, date) if employee else 0.0


def employee_cost_rate(employee, date):
	assignment = frappe.get_all(
		"Salary Structure Assignment",
		filters={"employee": employee, "docstatus": 1, "from_date": ["<=", getdate(date)]},
		fields=["name", "base", "salary_structure"],
		order_by="from_date desc",
		limit=1,
	)
	if not assignment or not flt(assignment[0].base):
		return 0.0

	hours = _period_hours(assignment[0].salary_structure, date)
	if not hours:
		return 0.0
	multiplier = flt(settings().overhead_multiplier) or 1
	return round(gross_pay(employee, assignment[0], date) / hours * multiplier, 2)


def gross_pay(employee, assignment, date):
	"""A full period's earnings on the person's salary structure.

	`base` on the assignment is only the input to the structure's formulas — in
	practice Basic — so HRA and allowances are read by letting HRMS work the
	structure out, as it does for a salary slip preview. Earnings are taken at
	their full-period value (`default_amount`): leave taken that month is not a
	cheaper hour. One-off Additional Salary and statistical components are not pay
	for an hour of work.
	"""
	from hrms.payroll.doctype.salary_structure.salary_structure import _make_salary_slip

	# Once per person and month in a request: a backfill asks for the same month many times.
	if not hasattr(frappe.local, "ob_gross_pay"):
		frappe.local.ob_gross_pay = {}
	cache = frappe.local.ob_gross_pay
	key = (employee, assignment.name, str(get_first_day(date)))
	if key in cache:
		return cache[key]
	try:
		# HRMS would take the assignment in force at the start of the month; the
		# day's own one is wanted, so a mid-month raise prices only the days after it.
		slip = frappe.new_doc("Salary Slip")
		slip._salary_structure_assignment = frappe.db.get_value(
			"Salary Structure Assignment", assignment.name, "*", as_dict=True
		)
		slip = _make_salary_slip(
			assignment.salary_structure,
			target_doc=slip,
			employee=employee,
			posting_date=getdate(date),
			for_preview=1,
			# Whoever submits a day may not read Employee records; their own pay is still their cost.
			ignore_permissions=True,
		)
		gross = sum(
			flt(row.default_amount)
			for row in slip.earnings
			if not (row.additional_salary or row.statistical_component or row.do_not_include_in_total)
		)
	except Exception:
		frappe.log_error(title=f"Could not work out gross pay for {employee}")
		gross = 0
	# A structure HRMS cannot evaluate still leaves the assignment's own figure.
	cache[key] = gross or flt(assignment.base)
	return cache[key]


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


def rerate_submitted_hours(dry_run=False):
	"""Price every submitted timesheet row again from the gross pay in force on its day.

	Rates are frozen at submit, so this is a correction, not a habit: it exists
	because cost was once read from Basic alone, and some days were submitted
	before costing existed at all. A row whose person has no salary on record
	keeps what it has. Returns what changed, per person.
	"""
	rows = frappe.db.sql(
		"""
		select detail.name, detail.hours, detail.costing_rate, detail.task, detail.project, detail.parent,
			sheet.employee, sheet.employee_name, sheet.start_date, sheet.exchange_rate
		from `tabTimesheet Detail` detail
		join `tabTimesheet` sheet on sheet.name = detail.parent
		where sheet.docstatus = 1 and ifnull(sheet.employee, '') != ''
		""",
		as_dict=True,
	)
	changed, sheets, tasks, projects = {}, set(), set(), set()
	for row in rows:
		rate = employee_cost_rate(row.employee, row.start_date)
		if not rate or abs(rate - flt(row.costing_rate)) < 0.005:
			continue
		person = changed.setdefault(row.employee_name, {"rows": 0, "hours": 0.0, "before": 0.0, "after": 0.0})
		person["rows"] += 1
		person["hours"] += flt(row.hours)
		person["before"] += flt(row.costing_rate) * flt(row.hours)
		person["after"] += rate * flt(row.hours)
		if dry_run:
			continue
		exchange = flt(row.exchange_rate) or 1
		frappe.db.set_value(
			"Timesheet Detail",
			row.name,
			{
				"costing_rate": rate,
				"costing_amount": rate * flt(row.hours),
				"base_costing_rate": rate * exchange,
				"base_costing_amount": rate * flt(row.hours) * exchange,
			},
			update_modified=False,
		)
		sheets.add(row.parent)
		row.task and tasks.add(row.task)
		row.project and projects.add(row.project)

	if not dry_run:
		_retotal(sheets, tasks, projects)
	return {name: {key: round(value, 2) for key, value in figures.items()} for name, figures in changed.items()}


def _retotal(sheets, tasks, projects):
	"""The sums ERPNext keeps on the timesheet, task and project, worked out again."""
	for sheet in sheets:
		cost, base_cost = frappe.db.sql(
			"select sum(costing_amount), sum(base_costing_amount) from `tabTimesheet Detail` where parent = %s",
			sheet,
		)[0]
		frappe.db.set_value(
			"Timesheet",
			sheet,
			{"total_costing_amount": flt(cost), "base_total_costing_amount": flt(base_cost)},
			update_modified=False,
		)
	for task in tasks:
		doc = frappe.get_doc("Task", task)
		doc.update_time_and_costing()
		frappe.db.set_value("Task", task, "total_costing_amount", doc.total_costing_amount, update_modified=False)
	for project in projects:
		doc = frappe.get_doc("Project", project)
		doc.update_costing()
		frappe.db.set_value(
			"Project",
			project,
			{
				"total_costing_amount": doc.total_costing_amount,
				"gross_margin": doc.gross_margin,
				"per_gross_margin": doc.per_gross_margin,
			},
			update_modified=False,
		)
