import frappe
from frappe import _
from frappe.utils import getdate, today

from ob_projects.api.access import assert_internal
from ob_projects.api.blocks import blocks_for
from ob_projects.api.boards import DONE_STATUSES
from ob_projects.api.cards import get_task_cards
from ob_projects.api.meta import team_members
from ob_projects.api.settings import workday
from ob_projects.api.teams import members_of, team_filter

MAX_RANGE_DAYS = 14


@frappe.whitelist()
def get_team_schedule(start, end=None, project=None, team=None):
	"""Every team member's blocks between two dates, their open load, and the work not yet placed."""
	assert_internal()
	start_date = getdate(start)
	end_date = getdate(end or start)
	if end_date < start_date:
		frappe.throw(_("The end date must be on or after the start date."))
	if (end_date - start_date).days >= MAX_RANGE_DAYS:
		frappe.throw(_("Pick a range of {0} days or fewer.").format(MAX_RANGE_DAYS))

	# Administrator holds an Employee record on some sites but is not a resource.
	people = [person for person in team_members() if person["user"] != "Administrator"]
	in_team = members_of(team)
	if in_team is not None:
		people = [person for person in people if person["user"] in in_team]
	tasks_by_user, assigned_tasks = _open_assignments()
	team_tasks = set().union(*(tasks_by_user.get(person["user"], set()) for person in people)) if people else set()
	scope = ([["project", "=", project]] if project else []) + team_filter(team)
	names = list(team_tasks) or [""]

	blocks = blocks_for([person["user"] for person in people], start_date, end_date, project=project)
	open_tasks = frappe.get_all(
		"Task",
		filters=[["name", "in", names], ["cycle_status", "not in", DONE_STATUSES], *scope],
		fields=["name", "planned_date", "exp_end_date", "bounce_count"],
	)
	# Shared work is placed per person, so "not scheduled" is per person too: a task
	# Harris has booked is still waiting for Surya's sitting.
	placed_by_user = {}
	for block in blocks:
		if block.task:
			placed_by_user.setdefault(block.user, set()).add(block.task)
	users_by_task = {}
	for user, task_names in tasks_by_user.items():
		for task_name in task_names:
			users_by_task.setdefault(task_name, set()).add(user)
	unplaced = [
		task.name
		for task in open_tasks
		if any(task.name not in placed_by_user.get(user, set()) for user in users_by_task.get(task.name, ()))
	]

	now = getdate(today())
	rows = []
	for person in people:
		mine = tasks_by_user.get(person["user"], set())
		their_open = [task for task in open_tasks if task.name in mine]
		rows.append(
			{
				**person,
				"blocks": [block for block in blocks if block.user == person["user"]],
				"open_count": len(their_open),
				"unscheduled_count": sum(
					1 for task in their_open if task.name not in placed_by_user.get(person["user"], set())
				),
				"overdue_count": sum(1 for task in their_open if task.exp_end_date and getdate(task.exp_end_date) < now),
				"bounced_count": sum(1 for task in their_open if task.bounce_count),
			}
		)

	return {
		"workday": workday(),
		"start": str(start_date),
		"end": str(end_date),
		"people": rows,
		"backlog": {
			"unassigned": _by_due_date(
				get_task_cards(
					[["name", "not in", list(assigned_tasks) or [""]], ["cycle_status", "not in", DONE_STATUSES], *scope],
					limit=100,
				)
			),
			"unscheduled": _by_due_date(
				get_task_cards(
					[["name", "in", unplaced or [""]], *scope],
					limit=200,
				)
			),
		},
	}


def _open_assignments():
	todos = frappe.get_all(
		"ToDo",
		filters={"reference_type": "Task", "status": "Open", "reference_name": ["is", "set"]},
		fields=["reference_name", "allocated_to"],
	)
	tasks_by_user = {}
	for todo in todos:
		tasks_by_user.setdefault(todo.allocated_to, set()).add(todo.reference_name)
	return tasks_by_user, {todo.reference_name for todo in todos}


def _by_due_date(cards):
	return sorted(cards, key=lambda card: (card.exp_end_date is None, str(card.exp_end_date or "")))
