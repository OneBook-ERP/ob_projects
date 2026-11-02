"""Reports for whoever answers for delivery.

Three questions, from the data the app already keeps: how each project is going
against what it was sold as, how each person's week actually went, and which
tasks took a strange amount of time. System Managers only — these read across
every project and every person.
"""

import frappe
from frappe import _
from frappe.query_builder.functions import Sum
from frappe.utils import add_days, flt, getdate, time_diff_in_hours, today

from ob_projects.api.access import assert_internal, is_system_manager
from ob_projects.api.boards import CLIENT_STATUSES, DONE_STATUSES, REVIEW_STATUSES
from ob_projects.api.cards import users_info
from ob_projects.api.costing import working_days
from ob_projects.api.meta import team_members
from ob_projects.api.settings import workday

# How far a task may stray from its size before it is worth a second look.
OVER_RUN = 1.5
UNDER_RUN = 0.5
STALLED_DAYS = 7


def assert_can_report():
	assert_internal()
	if not is_system_manager():
		frappe.throw(_("Reports are for System Managers."), frappe.PermissionError)


@frappe.whitelist()
def get_delivery_report(stage=None):
	"""Per project: what was planned, what has been delivered, what it has cost."""
	assert_can_report()
	filters = {"status": ["!=", "Cancelled"]}
	if stage:
		filters["delivery_stage"] = stage
	projects = frappe.get_all(
		"Project",
		filters=filters,
		fields=[
			"name",
			"project_name",
			"customer",
			"delivery_stage",
			"project_owner",
			"expected_end_date",
			"estimated_hours",
			"billing_type",
			"agreed_hours",
			"contract_value",
			"total_costing_amount",
			"total_billable_amount",
			"total_billed_amount",
			"company",
		],
		order_by="modified desc",
		limit=500,
	)
	if not projects:
		return []

	names = [project.name for project in projects]
	tasks = _task_tallies(names)
	logged = _logged_hours("project", names)
	booked = _booked_hours("project", names)
	turnaround = _turnaround(names)
	owners = users_info({project.project_owner for project in projects})
	customers = dict(
		frappe.get_all(
			"Customer", filters={"name": ["in", [p.customer for p in projects if p.customer] or [""]]},
			fields=["name", "customer_name"], as_list=True,
		)
	)

	rows = []
	for project in projects:
		tally = tasks.get(project.name, {})
		estimated = flt(project.estimated_hours)
		spent = flt(logged.get(project.name))
		done = tally.get("done", 0)
		total = tally.get("total", 0)
		done_pct = round(done / total * 100, 1) if total else 0
		spent_pct = round(spent / estimated * 100, 1) if estimated else None
		rows.append(
			{
				**project,
				"customer_name": customers.get(project.customer),
				"owner_info": owners.get(project.project_owner),
				"tasks_total": total,
				"tasks_done": done,
				"tasks_open": total - done,
				"done_pct": done_pct,
				"estimated_hours": estimated,
				"logged_hours": round(spent, 2),
				"booked_hours": round(flt(booked.get(project.name)), 2),
				"variance_hours": round(spent - estimated, 2) if estimated else None,
				"spent_pct": spent_pct,
				# Under 1 means more delivered than the budget has been used.
				"efficiency": round(done_pct / spent_pct, 2) if spent_pct else None,
				"sent_back": tally.get("bounced", 0),
				"with_client": tally.get("with_client", 0),
				"in_review": tally.get("in_review", 0),
				"overdue": tally.get("overdue", 0),
				"review_hours": turnaround.get(project.name, {}).get("review"),
				"client_hours": turnaround.get(project.name, {}).get("client"),
				"verdict": _verdict(done_pct, spent_pct, estimated),
				**_money(project, done_pct),
			}
		)
	return rows


def _money(project, done_pct):
	"""Cost, value and margin. Earned margin is what the delivered work is worth
	against what it cost; invoiced margin is ERPNext's, once bills exist."""
	cost = flt(project.total_costing_amount)
	value = flt(project.contract_value)
	# Fixed price earns its value as the work is delivered; time and materials
	# earns what the hours logged are worth.
	earned = value * done_pct / 100 if project.billing_type != "Time and Materials" else flt(
		project.total_billable_amount
	)
	return {
		"contract_value": value,
		"agreed_hours": flt(project.agreed_hours),
		"hourly_value": round(value / flt(project.agreed_hours), 2) if flt(project.agreed_hours) else None,
		"cost_amount": round(cost, 2),
		"earned_amount": round(earned, 2),
		"earned_margin": round(earned - cost, 2) if value or earned else None,
		"earned_margin_pct": round((earned - cost) / earned * 100, 1) if earned else None,
		"billed_amount": flt(project.total_billed_amount),
		"currency": frappe.get_cached_value("Company", project.company, "default_currency")
		if project.company
		else frappe.defaults.get_global_default("currency"),
	}


@frappe.whitelist()
def get_people_report(start=None, end=None):
	"""Per person over a period: hours against capacity, and what came of them."""
	assert_can_report()
	start_date, end_date = _range(start, end)
	people = [person for person in team_members() if person["user"] != "Administrator"]
	users = [person["user"] for person in people]
	if not users:
		return {"start": str(start_date), "end": str(end_date), "people": []}

	capacity_hours = workday()["capacity_hours"]
	days = working_days(start_date, end_date)

	logged, billable = _logged_hours("user", users, start_date, end_date, with_billable=True)
	amounts = _logged_amounts("user", users, start_date, end_date)
	booked = _booked_hours("user", users, start_date, end_date)
	submitted = _submitted_days(users, start_date, end_date)
	worked = _worked_days(users, start_date, end_date)
	closed = _closed_tasks(users, start_date, end_date)

	rows = []
	for person in people:
		user = person["user"]
		capacity = days * capacity_hours
		hours = round(flt(logged.get(user)), 2)
		rows.append(
			{
				**person,
				"capacity_hours": capacity,
				"logged_hours": hours,
				"billable_hours": round(flt(billable.get(user)), 2),
				"booked_hours": round(flt(booked.get(user)), 2),
				"utilisation": round(hours / capacity * 100, 1) if capacity else None,
				"days_worked": len(worked.get(user, set())),
				"days_submitted": len(submitted.get(user, set())),
				"days_unsubmitted": len(worked.get(user, set()) - submitted.get(user, set())),
				"tasks_closed": closed.get(user, {}).get("closed", 0),
				"tasks_sent_back": closed.get(user, {}).get("bounced", 0),
				"cost_amount": round(flt(amounts.get(user, {}).get("cost")), 2),
				"value_amount": round(flt(amounts.get(user, {}).get("value")), 2),
				"cost_rate": round(flt(amounts.get(user, {}).get("cost")) / hours, 2) if hours else None,
			}
		)
	return {
		"start": str(start_date),
		"end": str(end_date),
		"working_days": days,
		"capacity_per_day": capacity_hours,
		"people": rows,
	}


@frappe.whitelist()
def get_task_report(start=None, end=None, project=None, user=None, flag=None, limit=500):
	"""Task by task: the size it was given against the hours it took, and what
	looks wrong — a long over-run, a suspiciously short one, work nobody has
	touched for a week, or rounds of rework."""
	assert_can_report()
	start_date, end_date = _range(start, end)

	blocks = frappe.get_all(
		"OB Time Entry",
		filters=[
			["task", "is", "set"],
			["entry_date", ">=", start_date],
			["entry_date", "<=", end_date],
			*([["project", "=", project]] if project else []),
			*([["user", "=", user]] if user else []),
		],
		fields=["task", "user", "entry_date", "from_time", "to_time", "timesheet"],
		limit=5000,
	)
	if not blocks:
		return []

	names = list({block.task for block in blocks})
	tasks = {
		task.name: task
		for task in frappe.get_all(
			"Task",
			filters={"name": ["in", names]},
			fields=[
				"name",
				"subject",
				"project",
				"ob_module",
				"cycle_status",
				"task_size",
				"expected_time",
				"bounce_count",
				"exp_end_date",
				"parent_task",
			],
		)
	}
	projects = dict(
		frappe.get_all("Project", filters={"name": ["in", list({t.project for t in tasks.values() if t.project}) or [""]]},
		fields=["name", "project_name"], as_list=True)
	)
	logged = _logged_hours("task", names)
	amounts = _logged_amounts("task", names)
	people = users_info({block.user for block in blocks})

	rows = []
	for name, task in tasks.items():
		mine = [block for block in blocks if block.task == name]
		booked_hours = sum(time_diff_in_hours(block.to_time, block.from_time) for block in mine)
		spent = flt(logged.get(name))
		expected = flt(task.expected_time)
		days = sorted({str(block.entry_date) for block in mine})
		last_day = getdate(days[-1])
		ratio = round(spent / expected, 2) if expected and spent else None
		row = {
			**task,
			"project_name": projects.get(task.project),
			"people": [people.get(block.user) for block in {block.user: block for block in mine}.values()],
			"expected_hours": expected,
			"logged_hours": round(spent, 2),
			"booked_hours": round(booked_hours, 2),
			"variance_hours": round(spent - expected, 2) if expected else None,
			"ratio": ratio,
			"sittings": len(mine),
			"days_spread": (getdate(days[-1]) - getdate(days[0])).days + 1,
			"first_day": days[0],
			"last_day": days[-1],
			"unsubmitted": sum(1 for block in mine if not block.timesheet),
			"cost_amount": round(flt(amounts.get(name, {}).get("cost")), 2),
			"value_amount": round(flt(amounts.get(name, {}).get("value")), 2),
			"margin_amount": round(
				flt(amounts.get(name, {}).get("value")) - flt(amounts.get(name, {}).get("cost")), 2
			),
		}
		row["flags"] = _task_flags(row, task, last_day)
		rows.append(row)

	if flag:
		rows = [row for row in rows if flag in row["flags"]]
	rows.sort(key=lambda row: (row["ratio"] is None, -(row["ratio"] or 0)))
	return rows[: int(limit)]


def _task_flags(row, task, last_day):
	flags = []
	if row["ratio"] and row["ratio"] >= OVER_RUN:
		flags.append("over_run")
	if row["ratio"] and row["ratio"] <= UNDER_RUN:
		flags.append("under_run")
	if not row["expected_hours"]:
		flags.append("no_size")
	if task.bounce_count:
		flags.append("reworked")
	if task.cycle_status not in DONE_STATUSES and (getdate(today()) - last_day).days > STALLED_DAYS:
		flags.append("stalled")
	if task.exp_end_date and task.cycle_status not in DONE_STATUSES and getdate(task.exp_end_date) < getdate(today()):
		flags.append("overdue")
	return flags


def _verdict(done_pct, spent_pct, estimated):
	if not estimated:
		return "no_estimate"
	if spent_pct is None or not spent_pct:
		return "not_started"
	if spent_pct > 100:
		return "over_budget"
	if done_pct >= 100:
		return "delivered"
	if not done_pct:
		# Hours going in with nothing delivered yet is only worth saying once
		# enough of the budget has gone to mean something.
		return "no_progress" if spent_pct >= 10 else "not_started"
	if spent_pct > done_pct * 1.15:
		return "burning_fast"
	if spent_pct < done_pct * 0.85:
		return "ahead"
	return "on_pace"


def _task_tallies(project_names):
	task = frappe.qb.DocType("Task")
	rows = (
		frappe.qb.from_(task)
		.select(task.project, task.cycle_status, task.bounce_count, task.exp_end_date)
		.where(task.project.isin(project_names))
		# Deliverables only: a part is counted through the task it belongs to, and
		# a review task is the overhead of reviewing one.
		.where(task.parent_task.isnull())
		.where(task.ob_review_for.isnull())
	).run(as_dict=True)
	now = getdate(today())
	tallies = {}
	for row in rows:
		tally = tallies.setdefault(
			row.project, {"total": 0, "done": 0, "bounced": 0, "with_client": 0, "in_review": 0, "overdue": 0}
		)
		tally["total"] += 1
		if row.cycle_status in DONE_STATUSES:
			tally["done"] += 1
			continue
		if row.bounce_count:
			tally["bounced"] += 1
		if row.cycle_status in CLIENT_STATUSES:
			tally["with_client"] += 1
		if row.cycle_status in REVIEW_STATUSES:
			tally["in_review"] += 1
		if row.exp_end_date and getdate(row.exp_end_date) < now:
			tally["overdue"] += 1
	return tallies


def _logged_hours(field, values, start=None, end=None, with_billable=False):
	"""Submitted timesheet hours, grouped by project, task or user."""
	detail = frappe.qb.DocType("Timesheet Detail")
	timesheet = frappe.qb.DocType("Timesheet")
	column = timesheet.user if field == "user" else detail[field]
	query = (
		frappe.qb.from_(detail)
		.join(timesheet)
		.on(detail.parent == timesheet.name)
		.select(column, Sum(detail.hours), Sum(detail.billing_hours))
		.where(column.isin(values) & (timesheet.docstatus == 1))
		.groupby(column)
	)
	if start:
		query = query.where(timesheet.start_date >= start).where(timesheet.start_date <= end)
	hours, billable = {}, {}
	for key, total, billed in query.run():
		hours[key] = flt(total)
		billable[key] = flt(billed)
	return (hours, billable) if with_billable else hours


def _logged_amounts(field, values, start=None, end=None):
	"""What submitted hours cost, and what they were worth, by task or person."""
	detail = frappe.qb.DocType("Timesheet Detail")
	timesheet = frappe.qb.DocType("Timesheet")
	column = timesheet.user if field == "user" else detail[field]
	query = (
		frappe.qb.from_(detail)
		.join(timesheet)
		.on(detail.parent == timesheet.name)
		.select(column, Sum(detail.costing_amount), Sum(detail.billing_amount))
		.where(column.isin(values) & (timesheet.docstatus == 1))
		.groupby(column)
	)
	if start:
		query = query.where(timesheet.start_date >= start).where(timesheet.start_date <= end)
	return {key: {"cost": flt(cost), "value": flt(value)} for key, cost, value in query.run()}


def _booked_hours(field, values, start=None, end=None):
	"""Hours on people's days that have not gone to a timesheet yet."""
	filters = [[field, "in", values], ["timesheet", "is", "not set"]]
	if start:
		filters += [["entry_date", ">=", start], ["entry_date", "<=", end]]
	totals = {}
	for block in frappe.get_all("OB Time Entry", filters=filters, fields=[field, "from_time", "to_time"], limit=5000):
		key = block.get(field)
		totals[key] = totals.get(key, 0) + time_diff_in_hours(block.to_time, block.from_time)
	return totals


def _turnaround(project_names):
	"""How long reviews and clients take, on average, per project."""
	return {
		project: {kind: round(sum(values) / len(values), 1) for kind, values in kinds.items()}
		for project, kinds in turnaround_spans(project_names).items()
	}


def turnaround_spans(project_names):
	"""Every wait for a review or a client decision, in hours, per project and kind."""
	log = frappe.qb.DocType("Task Cycle Log")
	task = frappe.qb.DocType("Task")
	rows = (
		frappe.qb.from_(log)
		.join(task)
		.on(log.task == task.name)
		.select(task.project, log.task, log.from_status, log.to_status, log.timestamp)
		.where(task.project.isin(project_names))
		.orderby(log.timestamp)
	).run(as_dict=True)

	waiting = {}
	spans = {}
	for row in rows:
		if row.to_status in ("Submitted for Review", "UAT Queued"):
			waiting[(row.task, row.to_status)] = row.timestamp
		decided = {
			"Owner Review": "Submitted for Review",
			"Owner Rejected": "Submitted for Review",
			"Client Review": "UAT Queued",
			"Client Approved": "UAT Queued",
			"Client Rejected": "UAT Queued",
		}.get(row.to_status)
		started = waiting.pop((row.task, decided), None) if decided else None
		if not started:
			continue
		kind = "review" if decided == "Submitted for Review" else "client"
		spans.setdefault(row.project, {}).setdefault(kind, []).append(time_diff_in_hours(row.timestamp, started))
	return spans


def _submitted_days(users, start, end):
	days = {}
	for sheet in frappe.get_all(
		"Timesheet",
		filters={"user": ["in", users], "docstatus": 1, "start_date": [">=", start], "end_date": ["<=", end]},
		fields=["user", "start_date"],
	):
		days.setdefault(sheet.user, set()).add(str(sheet.start_date))
	return days


def _worked_days(users, start, end):
	days = {}
	for block in frappe.get_all(
		"OB Time Entry",
		filters={"user": ["in", users], "entry_date": [">=", start], "entry_date": ["<=", end]},
		fields=["user", "entry_date"],
		limit=10000,
	):
		days.setdefault(block.user, set()).add(str(block.entry_date))
	return days


def _closed_tasks(users, start, end):
	"""Tasks each person closed in the period, and how many had been sent back."""
	log = frappe.qb.DocType("Task Cycle Log")
	task = frappe.qb.DocType("Task")
	rows = (
		frappe.qb.from_(log)
		.join(task)
		.on(log.task == task.name)
		.select(log.actor, task.name, task.bounce_count)
		.where(log.actor.isin(users) & (log.to_status == "Closed"))
		.where(log.timestamp >= start)
		.where(log.timestamp <= add_days(end, 1))
	).run(as_dict=True)
	tallies = {}
	for row in rows:
		tally = tallies.setdefault(row.actor, {"closed": 0, "bounced": 0})
		tally["closed"] += 1
		tally["bounced"] += 1 if row.bounce_count else 0
	return tallies


def _range(start, end):
	end_date = getdate(end or today())
	start_date = getdate(start or add_days(end_date, -6))
	if start_date > end_date:
		frappe.throw(_("The start of the period has to come before its end."))
	return start_date, end_date
