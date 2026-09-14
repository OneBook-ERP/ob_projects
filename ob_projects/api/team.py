import frappe
from frappe import _
from frappe.utils import getdate, today

from ob_projects.api.access import assert_internal
from ob_projects.api.boards import DONE_STATUSES
from ob_projects.api.cards import get_task_cards
from ob_projects.api.meta import team_members

# The working day availability is measured against.
WORKDAY = {"start_hour": 9, "end_hour": 18, "capacity_hours": 8}
MAX_RANGE_DAYS = 14


@frappe.whitelist()
def get_team_schedule(start, end=None, project=None):
	"""Every team member's scheduled tasks between two dates, their open load, and the work not yet placed."""
	assert_internal()
	start_date = getdate(start)
	end_date = getdate(end or start)
	if end_date < start_date:
		frappe.throw(_("The end date must be on or after the start date."))
	if (end_date - start_date).days >= MAX_RANGE_DAYS:
		frappe.throw(_("Pick a range of {0} days or fewer.").format(MAX_RANGE_DAYS))

	# Administrator holds an Employee record on some sites but is not a resource.
	people = [person for person in team_members() if person["user"] != "Administrator"]
	tasks_by_user, assigned_tasks = _open_assignments()
	team_tasks = set().union(*(tasks_by_user.get(person["user"], set()) for person in people))
	scope = [["project", "=", project]] if project else []
	names = list(team_tasks) or [""]

	scheduled = get_task_cards(
		[["name", "in", names], ["planned_date", ">=", start_date], ["planned_date", "<=", end_date], *scope],
		order_by="planned_start asc",
	)
	open_tasks = frappe.get_all(
		"Task",
		filters=[["name", "in", names], ["cycle_status", "not in", DONE_STATUSES], *scope],
		fields=["name", "planned_date", "exp_end_date", "bounce_count"],
	)

	now = getdate(today())
	rows = []
	for person in people:
		mine = tasks_by_user.get(person["user"], set())
		their_open = [task for task in open_tasks if task.name in mine]
		rows.append(
			{
				**person,
				"tasks": [card for card in scheduled if card.name in mine],
				"open_count": len(their_open),
				"unscheduled_count": sum(1 for task in their_open if not task.planned_date),
				"overdue_count": sum(1 for task in their_open if task.exp_end_date and getdate(task.exp_end_date) < now),
				"bounced_count": sum(1 for task in their_open if task.bounce_count),
			}
		)

	return {
		"workday": WORKDAY,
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
					[["name", "in", names], ["planned_date", "is", "not set"], ["cycle_status", "not in", DONE_STATUSES], *scope],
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
