"""Who is calling, and what they may reach.

OB Projects has two kinds of user: team members (anyone with an Employee
record, or a System Manager) and client users (website users whose Contact is
linked to a Customer). Frappe's role permissions only describe team members —
client users hold no Task or Project role, and a has_permission hook can only
deny, never grant — so every endpoint the client shell calls scopes access
through these helpers instead of frappe.has_permission alone.
"""

import frappe
from frappe import _


def is_internal(user=None):
	user = user or frappe.session.user
	if user == "Guest":
		return False
	if frappe.db.exists("Employee", {"user_id": user}):
		return True
	return is_system_manager(user)


def is_system_manager(user=None):
	return "System Manager" in frappe.get_roles(user or frappe.session.user)


def customer_for_user(user=None):
	user = user or frappe.session.user
	contact = frappe.db.get_value("Contact Email", {"email_id": user}, "parent")
	if not contact:
		return None
	return frappe.db.get_value(
		"Dynamic Link",
		{"parenttype": "Contact", "parent": contact, "link_doctype": "Customer"},
		"link_name",
	)


def assert_internal():
	if not is_internal():
		frappe.throw(_("Only team members can do this."), frappe.PermissionError)


def can_access_customer(customer):
	if not customer:
		return False
	if is_internal():
		return bool(frappe.has_permission("Customer", "read", customer))
	return customer_for_user() == customer


def assert_can_access_customer(customer):
	if not can_access_customer(customer):
		frappe.throw(_("Not permitted"), frappe.PermissionError)


def task_customer(task):
	if not task.project:
		return None
	return frappe.db.get_value("Project", task.project, "customer")


def assert_can_read_task(task):
	if is_internal():
		if frappe.has_permission("Task", "read", task):
			return
	else:
		customer = customer_for_user()
		if customer and customer == task_customer(task):
			return
	frappe.throw(_("Not permitted"), frappe.PermissionError)


def is_project_owner(task, user=None):
	user = user or frappe.session.user
	return user == task.project_owner or is_system_manager(user)


def has_app_permission(user=None):
	"""Who sees OB Projects on the apps screen: the team, and client users with a customer."""
	user = user or frappe.session.user
	return is_internal(user) or bool(customer_for_user(user))
