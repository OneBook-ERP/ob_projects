"""Saved views — the filter sets people pin to the sidebar.

A view is one page plus the state that page was in: its query (which client, which
date), its filters and its grouping. Private views belong to whoever made them;
shared views are visible to the whole team and only managers can publish them.
"""

import json

import frappe
from frappe import _

from ob_projects.api.access import assert_internal
from ob_projects.api.cards import users_info
from ob_projects.api.settings import can_manage

VIEW_FIELDS = ["name", "view_label", "route", "icon", "is_public", "pin_order", "view_state", "owner"]
MAX_VIEWS_PER_USER = 60


@frappe.whitelist()
def get_saved_views():
	assert_internal()
	user = frappe.session.user
	rows = frappe.get_all(
		"OB Saved View",
		or_filters=[["owner", "=", user], ["is_public", "=", 1]],
		fields=VIEW_FIELDS,
		order_by="pin_order asc, view_label asc",
		limit=500,
	)
	people = users_info({row.owner for row in rows})
	return {
		"can_share": can_manage(),
		"views": [
			{
				"name": row.name,
				"label": row.view_label,
				"route": row.route,
				"icon": row.icon or "bookmark",
				"is_public": bool(row.is_public),
				"is_mine": row.owner == user,
				"owner_info": people.get(row.owner),
				"state": _state(row.view_state),
			}
			for row in rows
		],
	}


@frappe.whitelist(methods=["POST"])
def save_view(label, route, state, icon=None, is_public=False, name=None):
	"""Create a pin, or update the one named. Saving over a shared view needs manage rights."""
	assert_internal()
	is_public = bool(frappe.parse_json(is_public))
	if is_public and not can_manage():
		frappe.throw(_("Only Projects Managers can share a view with the team."), frappe.PermissionError)

	view = _writable_view(name) if name else frappe.new_doc("OB Saved View")
	if not name:
		mine = frappe.db.count("OB Saved View", {"owner": frappe.session.user})
		if mine >= MAX_VIEWS_PER_USER:
			frappe.throw(_("You already have {0} saved views. Remove one first.").format(mine))
		view.pin_order = mine
	view.update(
		{
			"view_label": (label or "").strip(),
			"route": route,
			"icon": icon or "bookmark",
			"is_public": 1 if is_public else 0,
			"view_state": json.dumps(frappe.parse_json(state) or {}),
		}
	)
	view.save(ignore_permissions=True)
	return get_saved_views()


@frappe.whitelist(methods=["POST"])
def delete_view(name):
	assert_internal()
	_writable_view(name)
	frappe.delete_doc("OB Saved View", name, ignore_permissions=True)
	return get_saved_views()


@frappe.whitelist(methods=["POST"])
def reorder_views(names):
	"""Pins in the order the sidebar now shows them."""
	assert_internal()
	for order, name in enumerate(frappe.parse_json(names) or []):
		_writable_view(name)
		frappe.db.set_value("OB Saved View", name, "pin_order", order, update_modified=False)
	return get_saved_views()


def _writable_view(name):
	view = frappe.get_doc("OB Saved View", name)
	if view.owner != frappe.session.user and not can_manage():
		frappe.throw(_("That view belongs to someone else."), frappe.PermissionError)
	return view


def _state(value):
	try:
		return frappe.parse_json(value or "{}") or {}
	except ValueError:
		return {}
