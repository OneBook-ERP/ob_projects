"""Streaks: the habit of closing your own day.

A day is *kept* when a person submitted their timesheet for it and had nothing
overdue on it. Six of those in a row is a kept week, and that is what the home
page counts. Only days that are over can be kept — today is still in play, so it
is reported separately as what is left to do.

The count is deliberately simple and forgiving of history: assignment is read as
it stands today, because nothing records who a task belonged to last Tuesday.
"""

import frappe
from frappe import _
from frappe.utils import add_days, cint, getdate, nowdate

from ob_projects.api.access import assert_internal
from ob_projects.api.boards import DONE_STATUSES
from ob_projects.api.cards import users_info
from ob_projects.api.costing import settings
from ob_projects.api.teams import members_of, my_teams

# How far back a streak is counted. A run longer than this is still shown as
# "60+", which is enough for any milestone anyone will set.
WINDOW_DAYS = 60
# Days drawn as dots on the home page.
RECENT_DAYS = 14


def working_days_back(end, count):
	"""The last `count` working days up to and including `end`, oldest first."""
	per_week = cint(settings().working_days_per_week) or 6
	days = []
	day = getdate(end)
	while len(days) < count:
		if day.weekday() < per_week:
			days.append(day)
		day = add_days(day, -1)
	return list(reversed(days))


def _submitted(users, start, end):
	"""Which days each person has already put on a submitted timesheet."""
	days = {}
	for sheet in frappe.get_all(
		"Timesheet",
		# A day the noon job submitted for someone is on record, but they did not keep it.
		filters={
			"user": ["in", users],
			"docstatus": 1,
			"start_date": ["between", [start, end]],
			"ob_auto_submitted": ["!=", 1],
		},
		fields=["user", "start_date"],
		limit=0,
	):
		days.setdefault(sheet.user, set()).add(getdate(sheet.start_date))
	return days


def _overdue_by_day(users, days):
	"""How many tasks each person had overdue on each of these days.

	A task counts against a day when it was due before that day and was still
	open at the end of it. When it was closed comes from the cycle log, so a task
	finished late stops counting from the day it was finished.
	"""
	if not users or not days:
		return {}

	assigned = {}
	for row in frappe.get_all(
		"ToDo",
		filters={"reference_type": "Task", "status": "Open", "allocated_to": ["in", users]},
		fields=["reference_name", "allocated_to"],
		limit=0,
	):
		assigned.setdefault(row.reference_name, set()).add(row.allocated_to)
	# Tasks already closed have no open ToDo left, so their history has to be
	# read from the log as well or a late finish would never count.
	# A task is finished for its assignee from the client's approval; the owner's
	# close can come days later, and the wait should not count against them.
	closed = {}
	for row in frappe.get_all(
		"Task Cycle Log",
		filters={"to_status": ["in", DONE_STATUSES], "timestamp": [">=", days[0]]},
		fields=["task", "timestamp"],
		order_by="timestamp asc",
		limit=0,
	):
		closed.setdefault(row.task, getdate(row.timestamp))
	for row in frappe.get_all(
		"ToDo",
		filters={"reference_type": "Task", "status": "Closed", "allocated_to": ["in", users], "reference_name": ["in", list(closed) or [""]]},
		fields=["reference_name", "allocated_to"],
		limit=0,
	):
		assigned.setdefault(row.reference_name, set()).add(row.allocated_to)

	if not assigned:
		return {}
	tasks = frappe.get_all(
		"Task",
		filters={"name": ["in", list(assigned)], "exp_end_date": ["is", "set"]},
		fields=["name", "exp_end_date", "cycle_status"],
		limit=0,
	)

	counts = {}
	for task in tasks:
		due = getdate(task.exp_end_date)
		# Done with no finish in the window means it finished before the window.
		finished = closed.get(task.name, getdate(days[0])) if task.cycle_status in DONE_STATUSES else None
		for day in days:
			if due >= day:
				continue
			if finished and finished <= day:
				continue
			for user in assigned[task.name]:
				counts.setdefault(user, {}).setdefault(day, 0)
				counts[user][day] += 1
	return counts


def day_records(users, end=None, count=WINDOW_DAYS):
	"""Per person, one record per working day: kept, and why not if not.

	The last day is today, which cannot be kept yet — the caller decides what to
	do with it.
	"""
	users = [user for user in users if user]
	if not users:
		return {}
	days = working_days_back(end or nowdate(), count)
	submitted = _submitted(users, days[0], days[-1])
	overdue = _overdue_by_day(users, days)

	records = {}
	for user in users:
		mine = submitted.get(user, set())
		theirs = overdue.get(user, {})
		records[user] = [
			{
				"date": str(day),
				"submitted": day in mine,
				"overdue": theirs.get(day, 0),
				"kept": day in mine and not theirs.get(day, 0),
			}
			for day in days
		]
	return records


def run_of_kept_days(records):
	"""How many days in a row were kept, counting back from the last full day.

	Today is skipped: a day nobody has finished yet cannot break a streak.
	"""
	past = records[:-1]
	run = 0
	for record in reversed(past):
		if not record["kept"]:
			break
		run += 1
	return run


def best_run(records):
	best = run = 0
	for record in records[:-1]:
		run = run + 1 if record["kept"] else 0
		best = max(best, run)
	return best


def team_day_records(team, end=None, count=WINDOW_DAYS):
	"""A team keeps a day only when every one of its people kept it."""
	members = members_of(team) or []
	people = day_records(members, end=end, count=count)
	if not people:
		return [], {}
	days = [record["date"] for record in next(iter(people.values()))]
	shared = [
		{
			"date": date,
			"kept": all(person[index]["kept"] for person in people.values()),
			"submitted": all(person[index]["submitted"] for person in people.values()),
			"overdue": sum(person[index]["overdue"] for person in people.values()),
			"missing": [user for user, person in people.items() if not person[index]["kept"]],
		}
		for index, date in enumerate(days)
	]
	return shared, people


def milestones(scope=None):
	filters = {"disabled": 0}
	if scope:
		filters["scope"] = scope
	return frappe.get_all(
		"OB Streak Milestone",
		filters=filters,
		fields=["name", "title", "scope", "days", "reward", "icon"],
		order_by="days asc",
	)


def _milestone_progress(run, scope):
	"""What this run has already earned, and what the next one needs."""
	rows = milestones(scope)
	reached = [row for row in rows if run >= row.days]
	ahead = [row for row in rows if run < row.days]
	nxt = ahead[0] if ahead else None
	return {
		"reached": reached,
		"next": nxt,
		"to_go": (nxt.days - run) if nxt else 0,
	}


@frappe.whitelist()
def get_streaks(team=None):
	"""The caller's own streak, and their team's, for the home page."""
	assert_internal()
	user = frappe.session.user
	records = day_records([user])[user]
	run = run_of_kept_days(records)
	today = records[-1]

	team = team or (my_teams(user) or [None])[0]
	team_block = None
	if team:
		shared, people = team_day_records(team)
		if shared:
			everyone = users_info(list(people))
			team_block = {
				"team": team,
				"current": run_of_kept_days(shared),
				"best": best_run(shared),
				"recent": shared[-RECENT_DAYS:],
				"milestones": _milestone_progress(run_of_kept_days(shared), "Team"),
				"members": sorted(
					(
						{
							**(everyone.get(member) or {"user": member, "full_name": member}),
							"current": run_of_kept_days(person),
							"kept_today": person[-1]["kept"],
							"submitted_today": person[-1]["submitted"],
							"overdue_today": person[-1]["overdue"],
						}
						for member, person in people.items()
					),
					key=lambda row: (-row["current"], row["full_name"]),
				),
				"at_risk": [
					(everyone.get(member) or {"full_name": member})["full_name"]
					for member, person in people.items()
					if run_of_kept_days(person) and not person[-1]["submitted"]
				],
			}

	return {
		"date": str(getdate(nowdate())),
		"current": run,
		"best": best_run(records),
		"recent": records[-RECENT_DAYS:],
		"today": today,
		"milestones": _milestone_progress(run, "Person"),
		"my_team": team_block,
		"working_days_per_week": cint(settings().working_days_per_week) or 6,
	}


@frappe.whitelist()
def get_milestones():
	assert_internal()
	return frappe.get_all(
		"OB Streak Milestone",
		fields=["name", "title", "scope", "days", "reward", "icon", "disabled"],
		order_by="scope asc, days asc",
	)


@frappe.whitelist(methods=["POST"])
def save_milestone(title, scope, days, reward=None, icon=None, disabled=0, name=None):
	"""Managers decide what a run of days is worth."""
	_assert_can_manage()
	doc = frappe.get_doc("OB Streak Milestone", name) if name else frappe.new_doc("OB Streak Milestone")
	label = (title or "").strip()
	if name and name != label:
		frappe.rename_doc("OB Streak Milestone", name, label, force=True)
		doc = frappe.get_doc("OB Streak Milestone", label)
	doc.update(
		{
			"title": label,
			"scope": scope,
			"days": cint(days),
			"reward": (reward or "").strip() or None,
			"icon": (icon or "").strip() or "trophy",
			"disabled": cint(disabled),
		}
	)
	doc.save(ignore_permissions=True)
	return get_milestones()


@frappe.whitelist(methods=["POST"])
def delete_milestone(name):
	_assert_can_manage()
	frappe.delete_doc("OB Streak Milestone", name, ignore_permissions=True)
	return get_milestones()


def _assert_can_manage():
	from ob_projects.api.settings import can_manage

	assert_internal()
	if not can_manage():
		frappe.throw(_("Only Projects Managers can change milestones."), frappe.PermissionError)
