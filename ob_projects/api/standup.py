"""The standup as a board: every person's radar at once, for the team in scope."""

import frappe
from frappe.utils import getdate, today

from ob_projects.api.access import assert_internal
from ob_projects.api.boards import radar_for
from ob_projects.api.teams import members_of

# The order a standup talks about things in, most pressing first.
REASON_ORDER = ["bounced", "needs_clarification", "overdue", "slipped", "waiting", "unplanned", "planned"]


@frappe.whitelist()
def get_team_standup(team=None, date=None):
	"""Each task once, with the reasons of everyone whose radar it is on.

	Anyone internal may look: it shows no more than the team timeline already
	does, only grouped for talking through.
	"""
	assert_internal()
	day = getdate(date or today())
	cards = {}
	for user in _people(team):
		for row in radar_for(user, day):
			if row.name in cards:
				cards[row.name].reasons = _merged(cards[row.name].reasons, row.reasons)
			else:
				cards[row.name] = row
	return sorted(cards.values(), key=lambda card: (REASON_ORDER.index(card.reasons[0]), card.subject or ""))


def _people(team):
	if team:
		return members_of(team) or []
	return frappe.get_all(
		"ToDo",
		filters={"reference_type": "Task", "status": "Open"},
		pluck="allocated_to",
		distinct=True,
	)


def _merged(first, second):
	reasons = set(first) | set(second)
	# "planned" means nothing else is wrong; once something is, it says nothing.
	if len(reasons) > 1:
		reasons.discard("planned")
	return sorted(reasons, key=REASON_ORDER.index)
