import frappe
from frappe import _
from frappe.query_builder.functions import Sum
from frappe.utils import add_days, flt, getdate, time_diff_in_hours, today

from ob_projects.api.access import (
	assert_can_access_customer,
	assert_can_read_task,
	assert_internal,
	is_internal,
)
from ob_projects.api.cards import get_task_cards, users_info
from ob_projects.api.settings import can_manage
from ob_projects.api.teams import team_filter

DONE_STATUSES = ["Client Approved", "Closed"]
REVIEW_STATUSES = ["Submitted for Review", "Owner Review"]
CLIENT_STATUSES = ["UAT Queued", "Client Review"]
BOARD_LIMIT = 500
# A reviewer can hold a review task for every task in their queue. Those are
# worked from the Review queue, so the personal lists leave them out.
NOT_A_REVIEW = ["ob_review_for", "is", "not set"]


def _assert_self_or_system_manager(user):
	"""Check if the current user is accessing their own data or is a System Manager."""
	if user != frappe.session.user and "System Manager" not in frappe.get_roles():
		frappe.throw("Not permitted", frappe.PermissionError)


def _known_delivery_stages():
	"""Dynamically derive delivery stages from the Project doctype's delivery_stage field."""
	return frappe.get_meta("Project").get_field("delivery_stage").options.split("\n")


def _assigned_task_names(user):
	return frappe.get_all(
		"ToDo",
		filters={"reference_type": "Task", "allocated_to": user, "status": "Open"},
		pluck="reference_name",
	)


def _task_filters(filters):
	"""Translate the board filter bar's state into frappe filters."""
	filters = frappe.parse_json(filters) or {}
	out = []
	for field in ("project", "task_type", "ob_work_nature", "task_size", "priority", "cycle_status", "ob_module", "ob_team"):
		if filters.get(field):
			out.append([field, "=", filters[field]])
	if filters.get("assignee"):
		out.append(["name", "in", _assigned_task_names(filters["assignee"]) or [""]])
	if filters.get("bounced"):
		out.append(["bounce_count", ">", 0])
	if filters.get("needs_clarification"):
		out.append(["needs_clarification", "=", 1])
	if filters.get("search"):
		out.append(["subject", "like", f"%{filters['search']}%"])
	if filters.get("hide_done"):
		out.append(["cycle_status", "not in", DONE_STATUSES])

	# "Due" is the task's Expected End Date (a Datetime), so day windows are
	# half-open ranges rather than date equality.
	due = filters.get("due")
	now = today()
	if due == "overdue":
		# Under "<" Frappe reads a missing date as 0001-01-01: undated work is not late.
		out += [["exp_end_date", "is", "set"], ["exp_end_date", "<", now], ["cycle_status", "not in", DONE_STATUSES]]
	elif due == "today":
		out += [["exp_end_date", ">=", now], ["exp_end_date", "<", add_days(now, 1)]]
	elif due == "week":
		out += [["exp_end_date", ">=", now], ["exp_end_date", "<", add_days(now, 7)]]
	elif due == "none":
		out.append(["exp_end_date", "is", "not set"])
	return out


@frappe.whitelist()
def get_client_board(customer, filters=None, limit=BOARD_LIMIT, team=None):
	assert_can_access_customer(customer)

	project_names = frappe.get_all("Project", filters={"customer": customer}, pluck="name")
	if not project_names:
		return []

	rows = get_task_cards(
		# Clients see the work, not how the team split it up between themselves.
		[
			["project", "in", project_names],
			["parent_task", "is", "not set"],
			*team_filter(team),
			*_task_filters(filters),
		],
		order_by="modified desc",
		limit=limit,
	)
	if not is_internal():
		# Owner review feedback is internal; the client sees their own UAT comments instead.
		for row in rows:
			row.pop("last_rejection_reason", None)
	return rows


@frappe.whitelist()
def get_project_board(project, filters=None, limit=BOARD_LIMIT):
	"""One project's work, whether or not there is a client behind it."""
	assert_internal()
	if not frappe.has_permission("Project", "read", project):
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	# No team scope: the project was picked by name, and its tasks may sit under any team.
	return get_task_cards(
		[["project", "=", project], ["parent_task", "is", "not set"], *_task_filters(filters)],
		order_by="modified desc",
		limit=limit,
	)


@frappe.whitelist()
def get_resource_board(user=None, filters=None, limit=BOARD_LIMIT, team=None):
	user = user or frappe.session.user
	# Managers look at anyone's tasks from My Tasks; everyone else sees their own.
	if user != frappe.session.user:
		from ob_projects.api.settings import can_manage

		if not can_manage():
			frappe.throw(_("Not permitted"), frappe.PermissionError)

	task_names = _assigned_task_names(user)
	if not task_names:
		return []

	return get_task_cards(
		[["name", "in", task_names], NOT_A_REVIEW, *team_filter(team), *_task_filters(filters)],
		order_by="planned_date asc, exp_end_date asc",
		limit=limit,
	)


@frappe.whitelist()
def get_open_reviews():
	"""How many review tasks wait on me. They are worked from the Review queue, so
	My Tasks and My Day show this count instead of listing each one."""
	return open_review_count(frappe.session.user)


def open_review_count(user):
	return frappe.db.count(
		"Task",
		{
			"name": ["in", _assigned_task_names(user) or [""]],
			"ob_review_for": ["is", "set"],
			"cycle_status": ["not in", DONE_STATUSES],
		},
	)


@frappe.whitelist()
def get_owner_queue(project_owner=None):
	project_owner = project_owner or frappe.session.user
	_assert_self_or_system_manager(project_owner)

	return get_task_cards(
		{"project_owner": project_owner, "cycle_status": ["in", REVIEW_STATUSES]},
		order_by="bounce_count desc, modified asc",
	)


@frappe.whitelist()
def get_uat_queue(customer):
	assert_can_access_customer(customer)

	uat_queue_rows = frappe.get_all(
		"Client UAT Queue",
		filters={"customer": customer, "client_decision": "Pending"},
		fields=["name", "project", "task", "client_decision", "creation"],
		order_by="creation asc",
	)
	if not uat_queue_rows:
		return []

	tasks = {
		task.name: task
		for task in get_task_cards({"name": ["in", [row["task"] for row in uat_queue_rows]]})
	}
	for row in uat_queue_rows:
		task = tasks.get(row["task"]) or {}
		row["subject"] = task.get("subject", "")
		row["project_name"] = task.get("project_name")
		row["cycle_status"] = task.get("cycle_status")
		row["task_type"] = task.get("task_type")
		row["checklist_total"] = task.get("checklist_total", 0)
		row["checklist_done"] = task.get("checklist_done", 0)
		row["attachment_count"] = task.get("attachment_count", 0)
	return uat_queue_rows


@frappe.whitelist()
def get_cycle_log(task_name):
	assert_can_read_task(frappe.get_doc("Task", task_name))

	rows = frappe.get_all(
		"Task Cycle Log",
		filters={"task": task_name},
		fields=["name", "from_status", "to_status", "actor", "actor_role", "reason", "timestamp"],
		order_by="timestamp asc",
	)
	people = users_info({row.actor for row in rows})
	for row in rows:
		row.actor_info = people.get(row.actor)
	return rows


@frappe.whitelist()
def get_home_summary(user=None):
	user = user or frappe.session.user
	_assert_self_or_system_manager(user)

	now = today()
	task_names = _assigned_task_names(user) or [""]
	mine = {"name": ["in", task_names]}

	# Client Approved is done for the assignee — only the owner's close is left —
	# so it counts as finished here, as it does on Standup where this tile leads.
	due_today = frappe.db.count("Task", {**mine, "planned_date": now, "cycle_status": ["not in", DONE_STATUSES]})
	overdue = frappe.db.count("Task", {**mine, "planned_date": ["<", now], "cycle_status": ["not in", DONE_STATUSES]})
	completed_today = frappe.db.count("Task", {**mine, "planned_date": now, "cycle_status": ["in", DONE_STATUSES]})
	total_today = due_today + completed_today

	return {
		"due_today": due_today,
		"overdue": overdue,
		"completed_today": completed_today,
		"completion_pct": round((completed_today / total_today) * 100, 1) if total_today else 0,
		"open_tasks": frappe.db.count("Task", {**mine, "cycle_status": ["not in", DONE_STATUSES]}),
		"bounced": frappe.db.count(
			"Task", {**mine, "bounce_count": [">", 0], "cycle_status": ["not in", DONE_STATUSES]}
		),
		"waiting_on_client": frappe.db.count("Task", {**mine, "cycle_status": ["in", CLIENT_STATUSES]}),
		"awaiting_my_review": frappe.db.count(
			"Task", {"project_owner": user, "cycle_status": ["in", REVIEW_STATUSES]}
		),
		"submitted_trend": _submitted_trend(user, days=14),
	}


def _submitted_trend(user, days):
	"""Tasks the user submitted for review per day — their shipped work."""
	start = add_days(today(), -(days - 1))
	log = frappe.qb.DocType("Task Cycle Log")
	day = frappe.query_builder.functions.Date(log.timestamp)
	rows = dict(
		frappe.qb.from_(log)
		.select(day, frappe.query_builder.functions.Count("*"))
		.where(log.actor == user)
		.where(log.to_status == "Submitted for Review")
		.where(log.timestamp >= start)
		.groupby(day)
		.run()
	)
	counts = {str(getdate(key)): value for key, value in rows.items()}
	return [{"date": add_days(start, offset), "count": counts.get(add_days(start, offset), 0)} for offset in range(days)]


@frappe.whitelist()
def get_schedule(date, team=None):
	"""My Day: the blocks on this day, the work waiting for a time, and what other
	apps hand in through the `ob_projects_day_sources` hook."""
	from ob_projects.api.blocks import blocks_for

	user = frappe.session.user
	day = getdate(date)
	return {
		"blocks": blocks_for([user], day, day),
		**waiting_cards(user, day, team),
		"reviews": open_review_count(user),
		"outside": outside_day_cards(user, day, team),
	}


def waiting_cards(user, date, team=None):
	"""A person's open assigned tasks that need a time: `unscheduled` has no block
	anywhere, `carried_over` was worked on before `date` and has nothing since.
	Other apps call this so they list exactly the tasks My Day does."""
	day = getdate(date)
	task_names = _assigned_task_names(user)
	sittings = frappe.get_all(
		"OB Time Entry",
		filters=[["user", "=", user], ["task", "in", list(task_names) or [""]]],
		fields=["task", "entry_date"],
	)
	planned_from_today = {row.task for row in sittings if getdate(row.entry_date) >= day}
	worked_before = {row.task for row in sittings if getdate(row.entry_date) < day}

	open_tasks = get_task_cards(
		[["name", "in", task_names or [""]], ["cycle_status", "not in", DONE_STATUSES], NOT_A_REVIEW, *team_filter(team)],
		order_by="exp_end_date asc",
	)
	return {
		"unscheduled": [
			task for task in open_tasks if task.name not in planned_from_today and task.name not in worked_before
		],
		# Started, not finished, and every sitting is behind us: it needs a place today.
		"carried_over": [
			task
			for task in open_tasks
			if task.name in worked_before
			and task.name not in planned_from_today
			and task.cycle_status not in REVIEW_STATUSES + CLIENT_STATUSES
		],
	}


def outside_day_cards(user, date, team=None):
	"""Work other apps want on My Day. Each hook returns cards shaped
	{doctype, name, title, subtitle, due, minutes, url, group, group_label}.

	One app's error is logged and skipped rather than taking My Day down with it.
	"""
	cards = []
	for method in frappe.get_hooks("ob_projects_day_sources"):
		try:
			cards += frappe.get_attr(method)(user=user, date=date, team=team) or []
		except Exception:
			frappe.log_error(title=f"My Day source failed: {method}")
	return cards


@frappe.whitelist()
def get_standup_radar(user=None, date=None):
	user = user or frappe.session.user
	# Whoever runs the standup goes through each person's radar in turn.
	if user != frappe.session.user and not can_manage():
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	return radar_for(user, getdate(date or today()))


def radar_for(user, date):
	"""One person's standup: today's work and anything stuck, each with its reasons."""
	task_names = _assigned_task_names(user)
	if not task_names:
		return []

	sittings = frappe.get_all(
		"OB Time Entry",
		filters={"user": user, "task": ["in", task_names]},
		fields=["task", "entry_date"],
	)
	on_the_day = {row.task for row in sittings if getdate(row.entry_date) == date}
	later = {row.task for row in sittings if getdate(row.entry_date) > date}
	# Slipped: worked on an earlier day, with nothing booked since.
	slipped = {row.task for row in sittings if getdate(row.entry_date) < date} - on_the_day - later

	# Never booked at all: nobody has planned it, which is when work gets forgotten.
	# Booked only for a later day is planned, and stays off until that day.
	unplanned = set(task_names) - {row.task for row in sittings}

	rows = get_task_cards(
		[
			["name", "in", list(on_the_day | slipped | unplanned) or [""]],
			["cycle_status", "not in", DONE_STATUSES],
			# As on My Tasks: a review is worked from the Review queue.
			NOT_A_REVIEW,
		],
		order_by="bounce_count desc, modified asc",
	)
	for row in rows:
		# Work waiting on a reviewer or the client is out of the assignee's hands:
		# nothing booked since is expected, not a slip. My Day's carried_over agrees.
		waiting = row.cycle_status in REVIEW_STATUSES + CLIENT_STATUSES
		row.reasons = _radar_reasons(
			row,
			date,
			slipped=row.name in slipped and not waiting,
			unplanned=row.name in unplanned and not waiting,
		)
	return rows


def _radar_reasons(row, date, slipped=False, unplanned=False):
	reasons = []
	if row.bounce_count:
		reasons.append("bounced")
	if row.needs_clarification:
		reasons.append("needs_clarification")
	if row.exp_end_date and getdate(row.exp_end_date) < date:
		reasons.append("overdue")
	if slipped:
		reasons.append("slipped")
	if row.cycle_status in REVIEW_STATUSES + CLIENT_STATUSES:
		reasons.append("waiting")
	if unplanned:
		reasons.append("unplanned")
	return reasons or ["planned"]


@frappe.whitelist()
def get_delivery_pipeline(team=None):
	# get_list (not get_all) so User Permissions on Project are respected.
	projects = frappe.get_list(
		"Project",
		filters=[["ob_team", "=", team]] if team else None,
		fields=[
			"name",
			"project_name",
			"customer",
			"delivery_stage",
			"project_owner",
			"expected_end_date",
			"estimated_hours",
		],
		order_by="modified desc",
	)

	attach_project_rollups(projects)
	known_stages = _known_delivery_stages()
	pipeline = {stage: [] for stage in known_stages}
	for project in projects:
		stage = project["delivery_stage"]
		if stage not in known_stages:
			continue
		pipeline[stage].append(project)
	return pipeline


def _attach_effort(projects):
	"""Hours against the estimate: what has been logged, and what is booked but
	not yet submitted. Together they say how fast the budget is going."""
	names = [project.name for project in projects]
	detail = frappe.qb.DocType("Timesheet Detail")
	timesheet = frappe.qb.DocType("Timesheet")
	logged = dict(
		frappe.qb.from_(detail)
		.join(timesheet)
		.on(detail.parent == timesheet.name)
		.select(detail.project, Sum(detail.hours))
		.where(detail.project.isin(names) & (timesheet.docstatus == 1))
		.groupby(detail.project)
		.run()
	)

	booked = {}
	for block in frappe.get_all(
		"OB Time Entry",
		filters={"project": ["in", names or [""]], "timesheet": ["is", "not set"]},
		fields=["project", "from_time", "to_time"],
	):
		booked[block.project] = booked.get(block.project, 0) + time_diff_in_hours(block.to_time, block.from_time)

	for project in projects:
		project.logged_hours = round(flt(logged.get(project.name)), 2)
		project.booked_hours = round(flt(booked.get(project.name)), 2)


def attach_project_rollups(projects):
	if not projects:
		return
	names = [project.name for project in projects]
	task = frappe.qb.DocType("Task")
	counts = {}
	for project, status, bounce, count in (
		frappe.qb.from_(task)
		.select(task.project, task.cycle_status, task.bounce_count > 0, frappe.query_builder.functions.Count("*"))
		.where(task.project.isin(names))
		.groupby(task.project, task.cycle_status, task.bounce_count > 0)
		.run()
	):
		tally = counts.setdefault(project, {"task_total": 0, "task_done": 0, "task_bounced": 0, "task_in_client": 0})
		tally["task_total"] += count
		if status in DONE_STATUSES:
			tally["task_done"] += count
		elif bounce:
			tally["task_bounced"] += count
		if status in CLIENT_STATUSES:
			tally["task_in_client"] += count

	_attach_effort(projects)
	customers = dict(
		frappe.get_all(
			"Customer",
			filters={"name": ["in", [p.customer for p in projects if p.customer] or [""]]},
			fields=["name", "customer_name"],
			as_list=True,
		)
	)
	owners = users_info({project.project_owner for project in projects})
	for project in projects:
		project.update(counts.get(project.name, {"task_total": 0, "task_done": 0, "task_bounced": 0, "task_in_client": 0}))
		project.customer_name = customers.get(project.customer)
		project.owner_info = owners.get(project.project_owner)
