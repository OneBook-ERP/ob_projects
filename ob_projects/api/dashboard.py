"""What a projects manager opens the day with: how every team is doing, who is on
what right now, which work has stuck, and how each client's account stands.

Projects Managers and System Managers only. Money stays with System Managers,
as it does in the reports.
"""

import frappe
from frappe import _
from frappe.query_builder.functions import Count, Max, Min
from frappe.utils import add_days, flt, get_datetime, getdate, now_datetime, time_diff_in_hours, today

from ob_projects.api.access import assert_internal, is_system_manager
from ob_projects.api.boards import CLIENT_STATUSES, DONE_STATUSES, REVIEW_STATUSES
from ob_projects.api.cards import get_task_cards, users_info
from ob_projects.api.reports import _logged_hours, _money, _task_tallies, _verdict, turnaround_spans
from ob_projects.api.settings import can_manage, workday
from ob_projects.api.streaks import day_records
from ob_projects.api.teams import get_team_overview

# A review that has sat this long is the owner's bottleneck, not the assignee's.
REVIEW_WAIT_DAYS = 2
# Enough late tasks that the account is behind rather than wobbling.
BEHIND_OVERDUE = 3
STUCK_LIMIT = 15
STUCK_ORDER = ("bounced", "needs_clarification", "review_waiting", "slipped")
HEALTH_ORDER = ("behind", "at_risk", "on_track")


@frappe.whitelist()
def get_manager_dashboard():
	assert_internal()
	if not can_manage():
		frappe.throw(_("The team dashboard is for Projects Managers."), frappe.PermissionError)

	show_money = is_system_manager()
	overview = get_team_overview()
	stuck, stuck_total = _stuck()
	return {
		"teams": overview["teams"],
		"unassigned": overview["unassigned"],
		"people": _people_today(overview["teams"]),
		"stuck": stuck,
		"stuck_total": stuck_total,
		"clients": _clients(show_money),
		"show_money": show_money,
	}


def _people_today(teams):
	"""Everyone on a team, and anyone else holding work: what they're on, what
	they've booked today, and whether their last working day was submitted."""
	teams_of = {}
	for team in teams:
		for person in team["members"]:
			if person:
				teams_of.setdefault(person["user"], []).append(team["name"])

	open_work = _open_work_by_user()
	users = sorted(set(teams_of) | set(open_work))
	if not users:
		return []

	blocks = _todays_blocks(users)
	records = day_records(users, count=2)
	info = users_info(users)
	capacity = workday()["capacity_hours"]
	people = []
	for user in users:
		mine = blocks.get(user, [])
		# The last record is today, which nobody has submitted yet.
		last_day = (records.get(user) or [None, None])[-2]
		work = open_work.get(user, {"open": 0, "overdue": 0})
		people.append(
			{
				**info[user],
				"teams": teams_of.get(user, []),
				"now_on": _now_on(mine),
				"booked_today": round(sum(time_diff_in_hours(b.to_time, b.from_time) for b in mine), 2),
				"capacity_hours": capacity,
				"open_tasks": work["open"],
				"overdue": work["overdue"],
				"last_day": last_day and {"date": last_day["date"], "submitted": last_day["submitted"]},
			}
		)
	return people


def _open_work_by_user():
	todo = frappe.qb.DocType("ToDo")
	task = frappe.qb.DocType("Task")
	rows = (
		frappe.qb.from_(todo)
		.join(task)
		.on(todo.reference_name == task.name)
		.select(todo.allocated_to, task.exp_end_date)
		.where(
			(todo.reference_type == "Task")
			& (todo.status == "Open")
			& task.cycle_status.notin(DONE_STATUSES)
		)
	).run(as_dict=True)
	now = getdate(today())
	work = {}
	for row in rows:
		mine = work.setdefault(row.allocated_to, {"open": 0, "overdue": 0})
		mine["open"] += 1
		if row.exp_end_date and getdate(row.exp_end_date) < now:
			mine["overdue"] += 1
	return work


def _todays_blocks(users):
	rows = frappe.get_all(
		"OB Time Entry",
		filters={"user": ["in", users], "entry_date": today()},
		fields=["user", "task", "title", "project", "from_time", "to_time"],
		order_by="from_time asc",
	)
	subjects = dict(
		frappe.get_all(
			"Task",
			filters={"name": ["in", [row.task for row in rows if row.task] or [""]]},
			fields=["name", "subject"],
			as_list=True,
		)
	)
	blocks = {}
	for row in rows:
		row.subject = subjects.get(row.task) or row.title
		blocks.setdefault(row.user, []).append(row)
	return blocks


def _now_on(blocks):
	"""The sitting under way now; failing that the next one today, then the last."""
	now = now_datetime()
	current = next((b for b in blocks if get_datetime(b.from_time) <= now < get_datetime(b.to_time)), None)
	upcoming = next((b for b in blocks if get_datetime(b.from_time) > now), None)
	block, state = (current, "now") if current else (upcoming, "next") if upcoming else (
		(blocks[-1], "earlier") if blocks else (None, None)
	)
	if not block:
		return None
	return {
		"state": state,
		"task": block.task,
		"subject": block.subject,
		"from_time": block.from_time,
		"to_time": block.to_time,
	}


def _stuck():
	"""Work that will not move on its own, across every team."""
	reasons = {}

	def flag(name, reason):
		reasons.setdefault(name, []).append(reason)

	deliverable = {"cycle_status": ["not in", DONE_STATUSES], "ob_review_for": ["is", "not set"]}
	for row in frappe.get_all(
		"Task",
		filters={**deliverable, "bounce_count": [">=", 2]},
		pluck="name",
	):
		flag(row, "bounced")
	for row in frappe.get_all("Task", filters={**deliverable, "needs_clarification": 1}, pluck="name"):
		flag(row, "needs_clarification")
	for row in reviews_waiting():
		flag(row, "review_waiting")
	for row in _slipped():
		flag(row, "slipped")

	if not reasons:
		return [], 0
	cards = get_task_cards({"name": ["in", list(reasons)]})
	now = getdate(today())
	for card in cards:
		card.reasons = sorted(set(reasons[card.name]), key=STUCK_ORDER.index)
		if card.exp_end_date and getdate(card.exp_end_date) < now:
			card.reasons.append("overdue")
	cards.sort(key=lambda card: (STUCK_ORDER.index(card.reasons[0]), str(card.modified)))
	return cards[:STUCK_LIMIT], len(cards)


def reviews_waiting(project=None):
	"""Tasks whose latest submission has waited on the owner for days."""
	log = frappe.qb.DocType("Task Cycle Log")
	task = frappe.qb.DocType("Task")
	cutoff = add_days(now_datetime(), -REVIEW_WAIT_DAYS)
	query = (
		frappe.qb.from_(log)
		.join(task)
		.on(log.task == task.name)
		.select(log.task, Max(log.timestamp))
		.where((log.to_status == "Submitted for Review") & task.cycle_status.isin(REVIEW_STATUSES))
		.groupby(log.task)
	)
	if project:
		query = query.where(task.project == project)
	return [name for name, submitted in query.run() if get_datetime(submitted) < cutoff]


def _slipped():
	"""In progress, worked on an earlier day, and nothing booked since."""
	entry = frappe.qb.DocType("OB Time Entry")
	task = frappe.qb.DocType("Task")
	return [
		name
		for name, last_day in (
			frappe.qb.from_(entry)
			.join(task)
			.on(entry.task == task.name)
			.select(entry.task, Max(entry.entry_date))
			.where(task.cycle_status == "In Progress")
			.groupby(entry.task)
		).run()
		if getdate(last_day) < getdate(today())
	]


def _clients(show_money):
	"""Each client with open work, rolled up from their projects."""
	projects = frappe.get_all(
		"Project",
		filters={"status": "Open", "customer": ["is", "set"]},
		fields=[
			"name",
			"project_name",
			"customer",
			"estimated_hours",
			"billing_type",
			"agreed_hours",
			"contract_value",
			"total_costing_amount",
			"total_billable_amount",
			"total_billed_amount",
			"company",
		],
		limit=500,
	)
	if not projects:
		return []

	names = [project.name for project in projects]
	tallies = _task_tallies(names)
	logged = _logged_hours("project", names)
	spans = turnaround_spans(names)
	decisions, last_activity = _client_decisions(names)
	customers = list({project.customer for project in projects})
	uat = _uat_waiting(customers)
	customer_names = dict(
		frappe.get_all(
			"Customer", filters={"name": ["in", customers]}, fields=["name", "customer_name"], as_list=True
		)
	)

	clients = {}
	for project in projects:
		client = clients.setdefault(project.customer, _empty_client(project.customer, customer_names))
		tally = tallies.get(project.name, {})
		for key in ("total", "done", "overdue", "bounced", "with_client", "in_review"):
			client["tasks"][key] += tally.get(key, 0)
		estimated, spent = flt(project.estimated_hours), flt(logged.get(project.name))
		client["estimated_hours"] += estimated
		client["logged_hours"] += spent
		done_pct = round(tally.get("done", 0) / tally["total"] * 100, 1) if tally.get("total") else 0
		verdict = _verdict(done_pct, round(spent / estimated * 100, 1) if estimated else None, estimated)
		client["projects"].append({"name": project.name, "project_name": project.project_name, "verdict": verdict})
		client["client_spans"] += spans.get(project.name, {}).get("client", [])
		client["client_approved"] += decisions.get((project.name, "Client Approved"), 0)
		client["client_rejected"] += decisions.get((project.name, "Client Rejected"), 0)
		seen = last_activity.get(project.name)
		if seen and (not client["last_activity"] or seen > client["last_activity"]):
			client["last_activity"] = seen
		if show_money:
			client["money_rows"].append(_money(project, done_pct))

	rows = [_finish_client(client, uat.get(customer, {}), show_money) for customer, client in clients.items()]
	rows.sort(key=lambda row: (HEALTH_ORDER.index(row["health"]), -row["overdue"], row["customer_name"] or ""))
	return rows


def _empty_client(customer, customer_names):
	return {
		"customer": customer,
		"customer_name": customer_names.get(customer) or customer,
		"projects": [],
		"tasks": {"total": 0, "done": 0, "overdue": 0, "bounced": 0, "with_client": 0, "in_review": 0},
		"estimated_hours": 0,
		"logged_hours": 0,
		"client_spans": [],
		"client_approved": 0,
		"client_rejected": 0,
		"last_activity": None,
		"money_rows": [],
	}


def _finish_client(client, uat, show_money):
	tasks = client.pop("tasks")
	spans = client.pop("client_spans")
	money_rows = client.pop("money_rows")
	decided = client["client_approved"] + client["client_rejected"]
	row = {
		**client,
		"tasks_total": tasks["total"],
		"tasks_open": tasks["total"] - tasks["done"],
		"done_pct": round(tasks["done"] / tasks["total"] * 100, 1) if tasks["total"] else 0,
		"overdue": tasks["overdue"],
		"sent_back": tasks["bounced"],
		"in_review": tasks["in_review"],
		"with_client": tasks["with_client"],
		"estimated_hours": round(client["estimated_hours"], 1),
		"logged_hours": round(client["logged_hours"], 1),
		"uat_waiting": uat.get("count", 0),
		"uat_oldest_days": uat.get("oldest_days"),
		"client_turnaround_hours": round(sum(spans) / len(spans), 1) if spans else None,
		"rejection_pct": round(client["client_rejected"] / decided * 100, 1) if decided else None,
	}
	row["health"], row["health_reasons"] = _health(row)
	if show_money:
		row["money"] = _sum_money(money_rows)
	return row


def _health(row):
	"""On track, at risk or behind — and why, so the label can be argued with."""
	verdicts = {project["verdict"] for project in row["projects"]}
	reasons = []
	if "over_budget" in verdicts:
		reasons.append("over_budget")
	if row["overdue"] >= BEHIND_OVERDUE:
		reasons.append("many_overdue")
	if reasons:
		return "behind", reasons
	if row["overdue"]:
		reasons.append("overdue")
	if verdicts & {"burning_fast", "no_progress"}:
		reasons.append("burning_fast" if "burning_fast" in verdicts else "no_progress")
	return ("at_risk" if reasons else "on_track"), reasons


def _sum_money(rows):
	def total(key):
		values = [row[key] for row in rows if row[key] is not None]
		return round(sum(values), 2) if values else None

	earned = total("earned_amount")
	margin = total("earned_margin")
	return {
		"contract_value": total("contract_value"),
		"cost_amount": total("cost_amount"),
		"earned_amount": earned,
		"earned_margin": margin,
		"earned_margin_pct": round(margin / earned * 100, 1) if earned and margin is not None else None,
		"billed_amount": total("billed_amount"),
		# One company per client in practice; mixed currencies would need converting.
		"currency": rows[0]["currency"] if rows else None,
	}


def _client_decisions(project_names):
	"""Client approvals and rejections per project, and when each project last moved."""
	log = frappe.qb.DocType("Task Cycle Log")
	task = frappe.qb.DocType("Task")
	decisions = {}
	last_activity = {}
	for project, to_status, count, latest in (
		frappe.qb.from_(log)
		.join(task)
		.on(log.task == task.name)
		.select(task.project, log.to_status, Count("*"), Max(log.timestamp))
		.where(task.project.isin(project_names))
		.groupby(task.project, log.to_status)
	).run():
		decisions[(project, to_status)] = count
		if not last_activity.get(project) or latest > last_activity[project]:
			last_activity[project] = latest
	return decisions, last_activity


def _uat_waiting(customers):
	"""What sits with each client now, and since when.

	A queue row can stay Pending after its task has moved on (sent back, or
	decided for the client from the task), so the task's own status decides.
	"""
	queue = frappe.qb.DocType("Client UAT Queue")
	task = frappe.qb.DocType("Task")
	now = getdate(today())
	return {
		customer: {"count": count, "oldest_days": (now - getdate(oldest)).days}
		for customer, count, oldest in (
			frappe.qb.from_(queue)
			.join(task)
			.on(queue.task == task.name)
			.select(queue.customer, Count(queue.task).distinct(), Min(queue.creation))
			.where(
				queue.customer.isin(customers)
				& (queue.client_decision == "Pending")
				& task.cycle_status.isin(CLIENT_STATUSES)
			)
			.groupby(queue.customer)
		).run()
	}
