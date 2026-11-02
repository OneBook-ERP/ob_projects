"""Teams: who works together, and whose work you are looking at.

Everyone's work carries the team it belongs to, so a sales task stays on the
sales board and delivery keeps its own. People can be in more than one team,
and System Managers can look across all of them.
"""

import frappe
from frappe import _

from ob_projects.api.access import assert_internal, is_system_manager
from ob_projects.api.cards import users_info
from ob_projects.api.settings import can_manage


@frappe.whitelist()
def get_teams():
	"""Every team, with its people, and which of them are the caller's own."""
	assert_internal()
	teams = frappe.get_all(
		"OB Team", fields=["name", "team_name", "description", "sort_order", "share_outside"], order_by="sort_order asc, team_name asc"
	)
	members = {}
	for row in frappe.get_all(
		"OB Team Member", filters={"parenttype": "OB Team"}, fields=["parent", "user"], order_by="idx asc"
	):
		members.setdefault(row.parent, []).append(row.user)

	people = users_info({user for users in members.values() for user in users})
	mine = my_teams()
	return {
		"can_manage": can_manage(),
		"sees_every_team": is_system_manager(),
		"mine": mine,
		"teams": [
			{
				**team,
				"members": [people.get(user) for user in members.get(team.name, [])],
				"is_mine": team.name in mine,
			}
			for team in teams
		],
	}


@frappe.whitelist(methods=["POST"])
def save_team(team_name, members, description=None, name=None, share_outside=0):
	"""Create a team, or change who is in it."""
	_assert_can_manage()
	team = frappe.get_doc("OB Team", name) if name else frappe.new_doc("OB Team")
	label = (team_name or "").strip()
	if not label:
		frappe.throw(_("Give the team a name."))
	if name and name != label:
		frappe.rename_doc("OB Team", name, label, force=True)
		team = frappe.get_doc("OB Team", label)

	team.update(
		{
			"team_name": label,
			"description": (description or "").strip() or None,
			"share_outside": int(frappe.parse_json(share_outside) or 0),
		}
	)
	team.set("members", [])
	for user in frappe.parse_json(members) or []:
		team.append("members", {"user": user})
	team.save(ignore_permissions=True)
	return get_teams()


@frappe.whitelist(methods=["POST"])
def delete_team(name):
	"""Remove a team. The work it held keeps its own record of it."""
	_assert_can_manage()
	used = frappe.db.count("Project", {"ob_team": name}) + frappe.db.count("Task", {"ob_team": name})
	if used:
		frappe.throw(_("{0} is on {1} projects and tasks. Move them to another team first.").format(name, used))
	frappe.delete_doc("OB Team", name, ignore_permissions=True)
	return get_teams()


def my_teams(user=None):
	"""The teams this person belongs to."""
	user = user or frappe.session.user
	return frappe.get_all(
		"OB Team Member", filters={"parenttype": "OB Team", "user": user}, pluck="parent", order_by="idx asc"
	)


def team_filter(team=None):
	"""A filter for the team being looked at, if any.

	Picking a team shows its work **and** work nobody has filed under a team yet.
	Hiding the unfiled pool loses it: a backlog item with no team would be
	invisible from every team, so nobody would ever pick it up. Frappe reads an
	empty string in an `in` list as "not set", which covers the older rows that
	hold NULL. Picking nothing shows the lot.
	"""
	return [["ob_team", "in", [team, ""]]] if team else []


def members_of(team):
	if not team:
		return None
	return frappe.get_all("OB Team Member", filters={"parenttype": "OB Team", "parent": team}, pluck="user")


def _assert_can_manage():
	assert_internal()
	if not can_manage():
		frappe.throw(_("Only Projects Managers can change teams."), frappe.PermissionError)


@frappe.whitelist()
def get_team_overview():
	"""A card per team: who is in it, what it is carrying, how it is doing.

	The figures are the ones a lead asks for before opening the timeline — the
	work in hand, what has slipped, hours booked against the week's capacity, and
	whether the team is keeping its days.
	"""
	assert_internal()
	from ob_projects.api.streaks import run_of_kept_days, team_day_records

	overview = get_teams()
	week_start, week_end = _this_week()
	for team in overview["teams"]:
		members = [person["user"] for person in team["members"] if person]
		team["stats"] = _team_stats(team["name"], members, week_start, week_end)
		shared, people = team_day_records(team["name"], count=14)
		team["streak"] = run_of_kept_days(shared) if shared else 0
		team["at_risk"] = sum(1 for person in people.values() if not person[-1]["submitted"])
	overview["unassigned"] = _unteamed()
	return overview


def _this_week():
	from frappe.utils import add_days, getdate, nowdate

	today = getdate(nowdate())
	return add_days(today, -today.weekday()), add_days(today, 6 - today.weekday())


def _team_stats(team, members, week_start, week_end):
	from frappe.utils import getdate, nowdate, time_diff_in_hours

	from ob_projects.api.boards import DONE_STATUSES
	from ob_projects.api.costing import working_days
	from ob_projects.api.settings import workday

	today = getdate(nowdate())
	open_filters = {"ob_team": team, "cycle_status": ["not in", DONE_STATUSES]}
	booked = _booked_hours(team, week_start, week_end)
	day = workday()
	capacity = len(members) * day["capacity_hours"] * working_days(week_start, week_end)
	return {
		"people": len(members),
		"open_tasks": frappe.db.count("Task", open_filters),
		"overdue": frappe.db.count(
			"Task", {**open_filters, "exp_end_date": ["<", today]}
		),
		"due_this_week": frappe.db.count(
			"Task", {**open_filters, "exp_end_date": ["between", [week_start, week_end]]}
		),
		"waiting_on_client": frappe.db.count(
			"Task", {"ob_team": team, "cycle_status": ["in", ["UAT Queued", "Client Review"]]}
		),
		"closed_this_week": frappe.db.count(
			"Task",
			{
				"ob_team": team,
				"cycle_status": ["in", DONE_STATUSES],
				"modified": ["between", [week_start, week_end]],
			},
		),
		"projects": frappe.db.count("Project", {"ob_team": team, "status": "Open"}),
		"booked_hours": round(booked, 1),
		"capacity_hours": round(capacity, 1),
	}


def _booked_hours(team, start, end):
	"""Hours booked against this team's work in a period.

	Counted on the work, not on the people: someone in both sales and delivery
	would otherwise have their whole week added to each team. A block stores the
	sitting rather than its length, so the hours are added up here.
	"""
	from frappe.utils import time_diff_in_hours

	entry = frappe.qb.DocType("OB Time Entry")
	task = frappe.qb.DocType("Task")
	project = frappe.qb.DocType("Project")
	rows = (
		frappe.qb.from_(entry)
		.left_join(task)
		.on(entry.task == task.name)
		.left_join(project)
		.on(entry.project == project.name)
		.select(entry.from_time, entry.to_time)
		.where(entry.entry_date[start:end] & ((task.ob_team == team) | (project.ob_team == team)))
	).run(as_dict=True)
	return sum(time_diff_in_hours(row.to_time, row.from_time) for row in rows)


def _unteamed():
	"""Work nobody has put on a team yet, so it can't quietly go missing."""
	from ob_projects.api.boards import DONE_STATUSES

	return {
		"projects": frappe.db.count("Project", {"ob_team": ["in", [None, ""]], "status": "Open"}),
		"tasks": frappe.db.count("Task", {"ob_team": ["in", [None, ""]], "cycle_status": ["not in", DONE_STATUSES]}),
	}
