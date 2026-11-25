"""Weekly planning: what each person commits to on Monday, and how the week went.

A person plans their own week; a Projects Manager can plan anyone's. Neither
approves the other — the team is still learning which way round suits it.
"""

import frappe
from frappe import _
from frappe.utils import add_days, cint, flt, getdate, now_datetime, today

from ob_projects.api.access import assert_internal
from ob_projects.api.boards import DONE_STATUSES, NOT_A_REVIEW, _assigned_task_names
from ob_projects.api.cards import get_task_cards, users_info
from ob_projects.api.costing import working_days
from ob_projects.api.settings import can_manage, workday
from ob_projects.api.teams import members_of
from ob_projects.api.week_review import booked_hours_by_user, week_review

# A task with no size is planned at an hour, as My Day books it.
DEFAULT_HOURS = 1


@frappe.whitelist()
def get_week(user=None, week=None):
	user = _person(user)
	start = week_start(week or today())
	plan = _plan(user, start)
	items = _plan_cards(plan)
	goals = plan.goals if plan else []
	planned = {item.name for item in items}
	return {
		"user": user,
		"person": users_info([user]).get(user),
		"week_start": str(start),
		"week_end": str(week_end(start)),
		"closed": getdate(today()) > week_end(start),
		"capacity_hours": flt(plan.capacity_hours) if plan else capacity(start),
		"plan": _plan_header(plan),
		"goals": [_goal_dict(goal) for goal in goals],
		"items": items,
		"candidates": [card for card in _open_cards(user) if card.name not in planned],
		"review": week_review(user, start, week_end(start), items, goals),
	}


@frappe.whitelist(methods=["POST"])
def save_week_plan(user=None, week=None, items=None, note=None, goals=None):
	"""Replace the plan's goals and tasks. A task names its goal by the goal's key;
	without one it is planned on its own."""
	user = _person(user)
	start = week_start(week or today())
	plan = _plan(user, start) or _new_plan(user, start)
	carried = {row.task for row in plan.items if row.carried_over}
	carried_goals = {row.key for row in plan.goals if row.carried_over}
	if goals is not None:
		plan.set("goals", [])
		for goal in frappe.parse_json(goals) or []:
			plan.append(
				"goals",
				{
					"key": goal.get("key"),
					"title": goal.get("title"),
					"note": goal.get("note"),
					"planned_hours": flt(goal.get("planned_hours")),
					"done": cint(goal.get("done")),
					"carried_over": goal.get("key") in carried_goals,
				},
			)
	plan.set("items", [])
	for item in frappe.parse_json(items) or []:
		plan.append(
			"items",
			{
				"task": item["task"],
				"planned_hours": flt(item.get("planned_hours")),
				"goal": item.get("goal") or None,
				"carried_over": item["task"] in carried,
			},
		)
	plan.note = note if note is not None else plan.note
	plan.planned_by = frappe.session.user
	plan.save(ignore_permissions=True)
	return get_week(user, start)


@frappe.whitelist(methods=["POST"])
def mark_goal(user=None, week=None, key=None, done=1):
	"""Tick a goal done, or untick it, from the review."""
	user = _person(user)
	start = week_start(week or today())
	plan = _plan(user, start)
	goal = next((row for row in (plan.goals if plan else []) if row.key == key), None)
	if not goal:
		frappe.throw(_("That goal is not in this week's plan."))
	goal.done = cint(done)
	plan.save(ignore_permissions=True)
	return get_week(user, start)


@frappe.whitelist(methods=["POST"])
def save_week_review(user=None, week=None, review_note=None):
	user = _person(user)
	start = week_start(week or today())
	plan = _plan(user, start)
	if not plan:
		frappe.throw(_("There is no plan for this week to review."))
	plan.update(
		{"review_note": review_note, "reviewed_by": frappe.session.user, "reviewed_on": now_datetime()}
	)
	plan.save(ignore_permissions=True)
	return get_week(user, start)


@frappe.whitelist(methods=["POST"])
def carry_over(user=None, week=None):
	"""Put this week's unfinished commitments into next week's plan, with the
	hours still left on them."""
	user = _person(user)
	start = week_start(week or today())
	review = get_week(user, start)["review"]
	following = add_days(start, 7)
	plan = _plan(user, following) or _new_plan(user, following)
	already = {row.task for row in plan.items}
	titles = {row.title for row in plan.goals}
	for goal in review["goals"]:
		if goal["done"] or goal["title"] in titles:
			continue
		key = frappe.generate_hash(length=10)
		plan.append(
			"goals",
			{"key": key, "title": goal["title"], "note": goal["note"], "carried_over": 1,
			 "planned_hours": 0 if goal["tasks"] else goal["planned_hours"]},
		)
		_carry_tasks(plan, goal["tasks"], already, key)
	_carry_tasks(plan, review["loose"], already, None)
	plan.planned_by = plan.planned_by or frappe.session.user
	plan.save(ignore_permissions=True)
	return get_week(user, following)


def _carry_tasks(plan, rows, already, goal):
	"""Unfinished tasks into next week's plan, with the hours still left on them."""
	for row in rows:
		if row["done"] or row["name"] in already:
			continue
		left = flt(row["planned_hours"]) - flt(row["booked_hours"])
		plan.append(
			"items",
			{"task": row["name"], "planned_hours": left if left > 0 else row["planned_hours"], "carried_over": 1, "goal": goal},
		)
		already.add(row["name"])


@frappe.whitelist()
def get_team_week(team=None, week=None):
	"""Every person's plan in one table, for whoever runs the team."""
	assert_internal()
	if not can_manage():
		frappe.throw(_("The team's week is for Projects Managers."), frappe.PermissionError)
	start = week_start(week or today())
	end = week_end(start)
	users = _team_people(team)
	plans = {
		plan.user: plan
		for plan in frappe.get_all(
			"OB Week Plan",
			filters={"user": ["in", users or [""]], "week_start": start},
			fields=["name", "user", "capacity_hours", "reviewed_on"],
		)
	}
	booked = booked_hours_by_user(users, start, end)
	info = users_info(users)
	people = []
	for user in users:
		plan = plans.get(user)
		doc = frappe.get_doc("OB Week Plan", plan.name) if plan else None
		review = week_review(user, start, end, _plan_cards(doc), doc.goals)["totals"] if doc else None
		people.append(
			{
				**info[user],
				"has_plan": bool(plan),
				"reviewed": bool(plan and plan.reviewed_on),
				"capacity_hours": flt(plan.capacity_hours) if plan else capacity(start),
				"committed": review["committed"] if review else 0,
				"completed": review["completed"] if review else 0,
				"planned_hours": review["planned_hours"] if review else 0,
				"booked_hours": round(booked.get(user, 0), 2),
			}
		)
	people.sort(key=lambda person: (person["has_plan"], person["full_name"]))
	return {"week_start": str(start), "week_end": str(end), "people": people}


def week_start(date):
	day = getdate(date)
	return add_days(day, -day.weekday())


def week_end(start):
	"""The last working day: Saturday on a six-day week."""
	per_week = min(cint(frappe.db.get_single_value("OB Projects Settings", "working_days_per_week")) or 6, 7)
	return getdate(add_days(start, per_week - 1))


def capacity(start):
	return round(workday()["capacity_hours"] * working_days(start, week_end(start)), 1)


def _person(user):
	"""Whose week this is. Your own, or anyone's if you manage projects."""
	assert_internal()
	user = user or frappe.session.user
	if user != frappe.session.user and not can_manage():
		frappe.throw(_("You can plan only your own week."), frappe.PermissionError)
	return user


def _plan(user, start):
	name = frappe.db.get_value("OB Week Plan", {"user": user, "week_start": start})
	return frappe.get_doc("OB Week Plan", name) if name else None


def _new_plan(user, start):
	plan = frappe.new_doc("OB Week Plan")
	# Capacity is frozen with the plan: changing the working week later must not
	# rewrite what an earlier week was planned against.
	plan.update({"user": user, "week_start": start, "capacity_hours": capacity(start)})
	return plan


def _plan_header(plan):
	if not plan:
		return None
	return {
		key: plan.get(key)
		for key in ("name", "planned_by", "note", "review_note", "reviewed_by", "reviewed_on")
	}


def _goal_dict(goal):
	return {key: goal.get(key) for key in ("key", "title", "note", "planned_hours", "done", "carried_over")}


def _plan_cards(plan):
	if not plan or not plan.items:
		return []
	cards = {card.name: card for card in get_task_cards({"name": ["in", [row.task for row in plan.items]]})}
	items = []
	for row in plan.items:
		card = cards.get(row.task)
		if card:
			card.planned_hours = flt(row.planned_hours)
			card.carried_over = row.carried_over
			card.goal = row.goal
			items.append(card)
	return items


def _open_cards(user):
	cards = get_task_cards(
		[["name", "in", _assigned_task_names(user) or [""]], ["cycle_status", "not in", DONE_STATUSES], NOT_A_REVIEW],
		order_by="exp_end_date asc",
	)
	for card in cards:
		card.suggested_hours = round(flt(card.size_minutes) / 60, 2) if card.size_minutes else DEFAULT_HOURS
	return cards


def _team_people(team):
	if team:
		return members_of(team) or []
	return frappe.get_all(
		"Employee", filters={"status": "Active", "user_id": ["is", "set"]}, pluck="user_id", order_by="employee_name asc"
	)
