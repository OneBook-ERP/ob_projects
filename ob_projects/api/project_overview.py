"""One project at a glance: how it stands, what is holding it up, where the
hours went and who put them in.

Blockers come two ways. Most are read from the work itself — overdue, sent back,
waiting on a clarification, a review or the client — so nobody has to type them.
The rest (a decision, an access, a third party) are raised by hand as
`OB Project Blocker` rows. Money stays with System Managers, as everywhere else.
"""

import frappe
from frappe import _
from frappe.query_builder.functions import Max, Min, Sum
from frappe.utils import add_days, flt, getdate, time_diff_in_hours, today

from ob_projects.api.access import assert_internal, is_system_manager
from ob_projects.api.boards import CLIENT_STATUSES, DONE_STATUSES, attach_project_rollups
from ob_projects.api.cards import get_task_cards, users_info
from ob_projects.api.dashboard import reviews_waiting
from ob_projects.api.projects import project_health
from ob_projects.api.reports import _money
from ob_projects.api.week_plans import week_start

TREND_WEEKS = 12
ACTIVITY_LIMIT = 15
# UAT that has sat with the client this long is worth chasing.
UAT_WAIT_DAYS = 3
AUTO_ORDER = ("overdue", "bounced", "needs_clarification", "review_waiting", "uat_waiting")
PROJECT_FIELDS = [
	"name",
	"project_name",
	"customer",
	"status",
	"delivery_stage",
	"engagement",
	"ob_team",
	"project_owner",
	"expected_start_date",
	"expected_end_date",
	"estimated_hours",
	"agreed_hours",
	"billing_type",
	"contract_value",
	"total_costing_amount",
	"total_billable_amount",
	"total_billed_amount",
	"company",
]


@frappe.whitelist()
def get_project_overview(project):
	project = _readable_project(project)
	tasks = _deliverables(project.name)
	status = _status(tasks)
	overview = {
		"project": project,
		"status": status,
		"blockers": _auto_blockers(project.name),
		"manual_blockers": manual_blockers(project.name),
		"timing": _timing(project),
		"people": _people(project.name),
		"activity": _activity(project.name),
		"code": _code(project.name),
		"show_money": is_system_manager(),
	}
	if overview["show_money"]:
		overview["money"] = _money(project, status["done_pct"])
	return overview


@frappe.whitelist()
def save_blocker(project, title, details=None, waiting_on="Us", assigned_to=None, task=None, name=None):
	_readable_project(project)
	blocker = frappe.get_doc("OB Project Blocker", name) if name else frappe.new_doc("OB Project Blocker")
	if name and blocker.project != project:
		frappe.throw(_("This blocker belongs to another project."))
	blocker.update(
		{
			"project": project,
			"title": title,
			"details": details,
			"waiting_on": waiting_on or "Us",
			"assigned_to": assigned_to or None,
			"task": task or None,
		}
	)
	blocker.save()
	return manual_blockers(project)


@frappe.whitelist()
def set_blocker_status(name, status):
	blocker = frappe.get_doc("OB Project Blocker", name)
	_readable_project(blocker.project)
	if status not in ("Open", "Resolved"):
		frappe.throw(_("A blocker is either Open or Resolved."))
	blocker.status = status
	blocker.save()
	return manual_blockers(blocker.project)


def manual_blockers(project):
	rows = frappe.get_all(
		"OB Project Blocker",
		filters={"project": project},
		fields=[
			"name",
			"title",
			"details",
			"waiting_on",
			"assigned_to",
			"task",
			"status",
			"raised_by",
			"resolved_by",
			"resolved_on",
			"creation",
		],
		# Open first, then newest.
		order_by="status asc, creation desc",
	)
	people = users_info({row[key] for row in rows for key in ("assigned_to", "raised_by", "resolved_by")})
	subjects = dict(
		frappe.get_all(
			"Task", filters={"name": ["in", [row.task for row in rows if row.task] or [""]]}, fields=["name", "subject"], as_list=True
		)
	)
	today_date = getdate(today())
	for row in rows:
		row.assigned = people.get(row.assigned_to)
		row.raised = people.get(row.raised_by)
		row.resolved = people.get(row.resolved_by)
		row.task_subject = subjects.get(row.task)
		row.open_days = (today_date - getdate(row.creation)).days
	return rows


def _readable_project(name):
	assert_internal()
	if not frappe.db.exists("Project", name):
		frappe.throw(_("Project {0} not found.").format(name), frappe.DoesNotExistError)
	if not frappe.has_permission("Project", "read", name):
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	project = frappe.db.get_value("Project", name, PROJECT_FIELDS, as_dict=True)
	attach_project_rollups([project])
	project.health = project_health(project)
	return project


def _deliverables(project):
	# A part counts through the task it belongs to; a review task is the overhead of a review.
	return frappe.get_all(
		"Task",
		filters={"project": project, "parent_task": ["is", "not set"], "ob_review_for": ["is", "not set"]},
		fields=["name", "cycle_status", "exp_end_date", "bounce_count", "needs_clarification"],
		limit=5000,
	)


def _status(tasks):
	now = getdate(today())
	by_status = {}
	overdue = 0
	for task in tasks:
		by_status[task.cycle_status] = by_status.get(task.cycle_status, 0) + 1
		if task.cycle_status not in DONE_STATUSES and task.exp_end_date and getdate(task.exp_end_date) < now:
			overdue += 1
	done = sum(by_status.get(status, 0) for status in DONE_STATUSES)
	return {
		"by_status": by_status,
		"total": len(tasks),
		"done": done,
		"open": len(tasks) - done,
		"overdue": overdue,
		"done_pct": round(done / len(tasks) * 100, 1) if tasks else 0,
	}


def _auto_blockers(project):
	"""Work that will not move on its own, each with why."""
	reasons = {}

	def flag(name, reason):
		reasons.setdefault(name, []).append(reason)

	open_work = [
		["project", "=", project],
		["cycle_status", "not in", DONE_STATUSES],
		["ob_review_for", "is", "not set"],
	]
	# Frappe reads a missing date as 0001-01-01 under "<", so undated work is excluded first.
	late = [["exp_end_date", "is", "set"], ["exp_end_date", "<", today()]]
	for name in frappe.get_all("Task", filters=open_work + late, pluck="name"):
		flag(name, "overdue")
	for name in frappe.get_all("Task", filters=[*open_work, ["bounce_count", ">=", 2]], pluck="name"):
		flag(name, "bounced")
	for name in frappe.get_all("Task", filters=[*open_work, ["needs_clarification", "=", 1]], pluck="name"):
		flag(name, "needs_clarification")
	for name in reviews_waiting(project):
		flag(name, "review_waiting")
	waiting_since = _uat_waiting(project)
	for name in waiting_since:
		flag(name, "uat_waiting")

	if not reasons:
		return []
	cards = get_task_cards({"name": ["in", list(reasons)]})
	for card in cards:
		card.reasons = sorted(set(reasons[card.name]), key=AUTO_ORDER.index)
		card.uat_waiting_days = waiting_since.get(card.name)
	cards.sort(key=lambda card: (AUTO_ORDER.index(card.reasons[0]), str(card.exp_end_date or "9999")))
	return cards


def _uat_waiting(project):
	"""Tasks with the client for days, and for how many.

	A queue row can stay Pending after its task has moved on, so the task's own
	status decides, as on the manager dashboard.
	"""
	queue = frappe.qb.DocType("Client UAT Queue")
	task = frappe.qb.DocType("Task")
	now = getdate(today())
	waiting = {}
	for name, since in (
		frappe.qb.from_(queue)
		.join(task)
		.on(queue.task == task.name)
		.select(queue.task, Min(queue.creation))
		.where(
			(task.project == project)
			& (queue.client_decision == "Pending")
			& task.cycle_status.isin(CLIENT_STATUSES)
		)
		.groupby(queue.task)
	).run():
		days = (now - getdate(since)).days
		if days >= UAT_WAIT_DAYS:
			waiting[name] = days
	return waiting


def _timing(project):
	"""Hours against the estimate, and how they went in week by week.

	Logged is submitted timesheets plus what is still on people's days, the same
	two sources the reports add up.
	"""
	first_week = week_start(add_days(today(), -7 * (TREND_WEEKS - 1)))
	weeks = {add_days(first_week, 7 * index): 0.0 for index in range(TREND_WEEKS)}
	submitted = 0.0
	for day, hours in _timesheet_hours_by_day(project.name):
		submitted += hours
		start = week_start(day)
		if start in weeks:
			weeks[start] += hours
	booked = 0.0
	for block in frappe.get_all(
		"OB Time Entry",
		filters={"project": project.name, "timesheet": ["is", "not set"]},
		fields=["entry_date", "from_time", "to_time"],
		limit=5000,
	):
		hours = time_diff_in_hours(block.to_time, block.from_time)
		booked += hours
		start = week_start(block.entry_date)
		if start in weeks:
			weeks[start] += hours
	logged = submitted + booked
	estimated = flt(project.estimated_hours)
	return {
		"estimated_hours": estimated,
		"agreed_hours": flt(project.agreed_hours),
		"submitted_hours": round(submitted, 1),
		"booked_hours": round(booked, 1),
		"logged_hours": round(logged, 1),
		"used_pct": round(logged / estimated * 100, 1) if estimated else None,
		"start_date": project.expected_start_date,
		"end_date": project.expected_end_date,
		"days_left": (getdate(project.expected_end_date) - getdate(today())).days if project.expected_end_date else None,
		"weeks": [{"week": str(start), "hours": round(hours, 1)} for start, hours in weeks.items()],
	}


def _timesheet_hours_by_day(project):
	detail = frappe.qb.DocType("Timesheet Detail")
	timesheet = frappe.qb.DocType("Timesheet")
	return [
		(getdate(day), flt(hours))
		for day, hours in (
			frappe.qb.from_(detail)
			.join(timesheet)
			.on(detail.parent == timesheet.name)
			.select(timesheet.start_date, Sum(detail.hours))
			.where((detail.project == project) & (timesheet.docstatus == 1))
			.groupby(timesheet.start_date)
		).run()
	]


def _people(project):
	"""Everyone who has put hours in or holds open work here."""
	hours, last_seen = {}, {}
	detail = frappe.qb.DocType("Timesheet Detail")
	timesheet = frappe.qb.DocType("Timesheet")
	for user, total, latest in (
		frappe.qb.from_(detail)
		.join(timesheet)
		.on(detail.parent == timesheet.name)
		.select(timesheet.user, Sum(detail.hours), Max(timesheet.end_date))
		.where((detail.project == project) & (timesheet.docstatus == 1) & timesheet.user.isnotnull())
		.groupby(timesheet.user)
	).run():
		hours[user] = flt(total)
		last_seen[user] = getdate(latest)
	for block in frappe.get_all(
		"OB Time Entry",
		filters={"project": project, "timesheet": ["is", "not set"]},
		fields=["user", "entry_date", "from_time", "to_time"],
		limit=5000,
	):
		hours[block.user] = hours.get(block.user, 0) + time_diff_in_hours(block.to_time, block.from_time)
		day = getdate(block.entry_date)
		if not last_seen.get(block.user) or day > last_seen[block.user]:
			last_seen[block.user] = day

	open_tasks = _open_tasks_by_user(project)
	users = set(hours) | set(open_tasks)
	info = users_info(users)
	people = [
		{
			**info[user],
			"hours": round(hours.get(user, 0), 1),
			"open_tasks": open_tasks.get(user, {}).get("open", 0),
			"overdue": open_tasks.get(user, {}).get("overdue", 0),
			"last_worked": last_seen.get(user),
		}
		for user in users
	]
	people.sort(key=lambda person: (-person["hours"], -person["open_tasks"], person["full_name"]))
	return people


def _open_tasks_by_user(project):
	todo = frappe.qb.DocType("ToDo")
	task = frappe.qb.DocType("Task")
	now = getdate(today())
	work = {}
	for user, due in (
		frappe.qb.from_(todo)
		.join(task)
		.on(todo.reference_name == task.name)
		.select(todo.allocated_to, task.exp_end_date)
		.where(
			(todo.reference_type == "Task")
			& (todo.status == "Open")
			& (task.project == project)
			& task.cycle_status.notin(DONE_STATUSES)
		)
	).run():
		mine = work.setdefault(user, {"open": 0, "overdue": 0})
		mine["open"] += 1
		if due and getdate(due) < now:
			mine["overdue"] += 1
	return work


def _activity(project):
	log = frappe.qb.DocType("Task Cycle Log")
	task = frappe.qb.DocType("Task")
	rows = (
		frappe.qb.from_(log)
		.join(task)
		.on(log.task == task.name)
		.select(log.task, task.subject, log.from_status, log.to_status, log.actor, log.reason, log.timestamp)
		# A review task's own moves only echo the task it reviews.
		.where((task.project == project) & task.ob_review_for.isnull())
		.orderby(log.timestamp, order=frappe.qb.desc)
		.limit(ACTIVITY_LIMIT)
	).run(as_dict=True)
	actors = users_info({row.actor for row in rows})
	for row in rows:
		row.actor_info = actors.get(row.actor)
	return rows


def _code(project):
	"""Enough to say whether code is moving; the Code tab has the rest."""
	from ob_projects.api.github import project_repositories

	repositories = project_repositories(project)
	if not repositories:
		return None
	commits = frappe.get_all(
		"OB Git Commit",
		filters={"repository": ["in", repositories], "committed_at": [">=", add_days(today(), -7)]},
		pluck="name",
	)
	last_push = frappe.get_all(
		"OB Git Commit",
		filters={"repository": ["in", repositories], "pushed_at": ["is", "set"]},
		fields=["pushed_at"],
		order_by="pushed_at desc",
		limit=1,
	)
	return {
		"repositories": len(repositories),
		"commits_this_week": len(commits),
		"last_push": last_push[0].pushed_at if last_push else None,
	}
