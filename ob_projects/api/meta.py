import frappe

from ob_projects.api.access import assert_internal
from ob_projects.api.cards import users_info
from ob_projects.api.settings import task_sizes, work_natures
from ob_projects.api.teams import my_teams


@frappe.whitelist()
def get_board_meta():
	"""Everything the create dialogs and filter bar need to populate their pickers."""
	assert_internal()
	return {
		"users": team_members(),
		"projects": frappe.get_list(
			"Project",
			filters={"status": ["!=", "Cancelled"]},
			fields=["name", "project_name", "customer", "project_owner", "delivery_stage", "ob_team", "engagement"],
			order_by="modified desc",
			limit=500,
		),
		"customers": frappe.get_list(
			"Customer",
			fields=["name", "customer_name", "short_name"],
			order_by="customer_name asc",
			limit=500,
		),
		"task_types": frappe.get_all("Task Type", pluck="name", order_by="name asc"),
		"task_sizes": task_sizes(),
		"work_natures": work_natures(),
		"teams": frappe.get_all("OB Team", fields=["name", "team_name"], order_by="sort_order asc, team_name asc"),
		"my_teams": my_teams(),
		"modules": frappe.get_all(
			"OB Project Module", fields=["name", "module_name", "description"], order_by="sort_order asc, module_name asc"
		),
		"priorities": _options("Task", "priority"),
		"delivery_stages": _options("Project", "delivery_stage"),
		"cycle_statuses": _options("Task", "cycle_status"),
	}


@frappe.whitelist()
def search(query):
	assert_internal()
	query = (query or "").strip()
	if len(query) < 2:
		return {"tasks": [], "projects": [], "customers": []}
	like = f"%{query}%"
	return {
		"tasks": frappe.get_list(
			"Task",
			or_filters={"subject": ["like", like], "name": ["like", like]},
			fields=["name", "subject", "project", "cycle_status"],
			order_by="modified desc",
			limit=8,
		),
		"projects": frappe.get_list(
			"Project",
			or_filters={"project_name": ["like", like], "name": ["like", like]},
			fields=["name", "project_name", "customer"],
			limit=5,
		),
		"customers": frappe.get_list(
			"Customer",
			or_filters={"customer_name": ["like", like], "short_name": ["like", like]},
			fields=["name", "customer_name", "short_name"],
			limit=5,
		),
	}


def team_members():
	"""Active employees with an enabled login — the people work can be assigned to."""
	employee_users = frappe.get_all(
		"Employee", filters={"user_id": ["is", "set"], "status": "Active"}, pluck="user_id"
	)
	enabled = frappe.get_all("User", filters={"name": ["in", employee_users or [""]], "enabled": 1}, pluck="name")
	return sorted(users_info(enabled).values(), key=lambda person: person["full_name"].lower())


def _options(doctype, fieldname):
	return [option for option in frappe.get_meta(doctype).get_field(fieldname).options.split("\n") if option]
