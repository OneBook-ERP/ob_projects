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
		"OB Team", fields=["name", "team_name", "description", "sort_order"], order_by="sort_order asc, team_name asc"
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
def save_team(team_name, members, description=None, name=None):
	"""Create a team, or change who is in it."""
	_assert_can_manage()
	team = frappe.get_doc("OB Team", name) if name else frappe.new_doc("OB Team")
	label = (team_name or "").strip()
	if not label:
		frappe.throw(_("Give the team a name."))
	if name and name != label:
		frappe.rename_doc("OB Team", name, label, force=True)
		team = frappe.get_doc("OB Team", label)

	team.update({"team_name": label, "description": (description or "").strip() or None})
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

	Picking a team narrows everything to its work. Picking nothing shows the lot:
	most sites run one team, and work that belongs to no team has to stay visible.
	"""
	return [["ob_team", "=", team]] if team else []


def members_of(team):
	if not team:
		return None
	return frappe.get_all("OB Team Member", filters={"parenttype": "OB Team", "parent": team}, pluck="user")


def _assert_can_manage():
	assert_internal()
	if not can_manage():
		frappe.throw(_("Only Projects Managers can change teams."), frappe.PermissionError)
