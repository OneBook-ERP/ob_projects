import frappe


@frappe.whitelist()
def get_role():
	is_internal = bool(frappe.db.exists("Employee", {"user_id": frappe.session.user}))
	return {"is_internal": is_internal}
