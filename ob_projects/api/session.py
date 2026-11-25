import frappe

from ob_projects.api.access import customer_for_user, is_internal, is_system_manager
from ob_projects.api.attendance import can_see_attendance
from ob_projects.api.settings import can_manage


@frappe.whitelist()
def get_role():
	internal = is_internal()
	return {"is_internal": internal, "customer": None if internal else customer_for_user()}


@frappe.whitelist()
def get_session_user():
	user = frappe.session.user
	internal = is_internal()
	full_name, user_image = frappe.db.get_value("User", user, ["full_name", "user_image"]) or (user, None)
	customer = None if internal else customer_for_user()
	customer_name, short_name = (
		frappe.db.get_value("Customer", customer, ["customer_name", "short_name"]) if customer else (None, None)
	)
	return {
		"user": user,
		"full_name": full_name or user,
		"user_image": user_image,
		"is_internal": internal,
		"is_system_manager": is_system_manager(),
		"can_manage": internal and can_manage(),
		"can_see_attendance": internal and can_see_attendance(),
		# Only System Users can open Desk, so only they get the switcher's Desk entry.
		"can_open_desk": frappe.db.get_value("User", user, "user_type") == "System User",
		"customer": customer,
		"customer_name": customer_name,
		"customer_short_name": short_name,
	}
