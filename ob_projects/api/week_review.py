"""How a week went against its plan: what was finished, where the hours went,
and what came up that nobody planned for."""

import frappe
from frappe.utils import flt, getdate, time_diff_in_hours

from ob_projects.api.boards import DONE_STATUSES


def week_review(user, start, end, items, goals=()):
	"""The plan's goals and tasks set against the week. A goal is done when ticked,
	or when it has tasks and every one of them is done."""
	hours, other_hours = _hours_by_task(user, start, end)
	finished = _finished_on([item.name for item in items] + list(hours))
	planned = {item.name for item in items}

	rows = [
		{
			"name": item.name,
			"subject": item.subject,
			"project_name": item.project_name,
			"cycle_status": item.cycle_status,
			"goal": item.goal,
			"planned_hours": flt(item.planned_hours),
			"booked_hours": round(hours.get(item.name, 0), 2),
			"done": _done_by(item.cycle_status, finished.get(item.name), end),
			"carried_over": item.carried_over,
		}
		for item in items
	]
	goal_rows = [_goal_row(goal, [row for row in rows if row["goal"] == goal.key]) for goal in goals]
	loose = [row for row in rows if not row["goal"]]
	unplanned = _unplanned(hours, planned, finished, end)
	return {
		"items": rows,
		"goals": goal_rows,
		"loose": loose,
		"unplanned": unplanned,
		"totals": {
			# What was committed is each goal plus each task planned on its own.
			"committed": len(goal_rows) + len(loose),
			"completed": sum(1 for row in goal_rows + loose if row["done"]),
			"planned_hours": round(sum(flt(goal.planned_hours) for goal in goals) + sum(row["planned_hours"] for row in rows), 2),
			"booked_planned_hours": round(sum(row["booked_hours"] for row in rows), 2),
			"booked_unplanned_hours": round(sum(row["booked_hours"] for row in unplanned), 2),
			"other_hours": round(other_hours, 2),
		},
	}


def _goal_row(goal, tasks):
	tasks_done = sum(1 for task in tasks if task["done"])
	return {
		"key": goal.key,
		"title": goal.title,
		"note": goal.note,
		"ticked": bool(goal.done),
		"done": bool(goal.done) or (bool(tasks) and tasks_done == len(tasks)),
		"carried_over": goal.carried_over,
		"tasks": tasks,
		"tasks_done": tasks_done,
		"tasks_total": len(tasks),
		"planned_hours": round(flt(goal.planned_hours) + sum(task["planned_hours"] for task in tasks), 2),
		"booked_hours": round(sum(task["booked_hours"] for task in tasks), 2),
	}


def booked_hours_by_user(users, start, end):
	totals = {}
	for block in frappe.get_all(
		"OB Time Entry",
		filters={"user": ["in", users or [""]], "entry_date": ["between", [start, end]]},
		fields=["user", "from_time", "to_time"],
	):
		totals[block.user] = totals.get(block.user, 0) + time_diff_in_hours(block.to_time, block.from_time)
	return totals


def _hours_by_task(user, start, end):
	"""Hours on each task this week, and hours on sittings with no task at all."""
	by_task, other = {}, 0
	for block in frappe.get_all(
		"OB Time Entry",
		filters={"user": user, "entry_date": ["between", [start, end]]},
		fields=["task", "from_time", "to_time"],
	):
		hours = time_diff_in_hours(block.to_time, block.from_time)
		if block.task:
			by_task[block.task] = by_task.get(block.task, 0) + hours
		else:
			other += hours
	return by_task, other


def _finished_on(tasks):
	"""When each task first reached a done status."""
	finished = {}
	for row in frappe.get_all(
		"Task Cycle Log",
		filters={"task": ["in", tasks or [""]], "to_status": ["in", DONE_STATUSES]},
		fields=["task", "timestamp"],
		order_by="timestamp asc",
	):
		finished.setdefault(row.task, getdate(row.timestamp))
	return finished


def _done_by(cycle_status, finished_on, end):
	"""Done in this week's terms: finished by its last day. Work finished later
	still counts as unfinished when looking back at this week."""
	if cycle_status not in DONE_STATUSES:
		return False
	return finished_on is None or finished_on <= getdate(end)


def _unplanned(hours, planned, finished, end):
	names = [name for name in hours if name not in planned]
	if not names:
		return []
	tasks = frappe.get_all(
		"Task",
		filters={"name": ["in", names]},
		fields=["name", "subject", "project", "cycle_status"],
	)
	return sorted(
		(
			{
				"name": task.name,
				"subject": task.subject,
				"project": task.project,
				"cycle_status": task.cycle_status,
				"booked_hours": round(hours[task.name], 2),
				"done": _done_by(task.cycle_status, finished.get(task.name), end),
			}
			for task in tasks
		),
		key=lambda row: -row["booked_hours"],
	)
