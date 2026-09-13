import frappe


@frappe.whitelist()
def get_role():
	is_internal = bool(frappe.db.exists("Employee", {"user_id": frappe.session.user}))
	customer = None
	if not is_internal:
		contact_name = frappe.db.get_value(
			"Contact Email", {"email_id": frappe.session.user}, "parent"
		)
		if contact_name:
			customer = frappe.db.get_value(
				"Dynamic Link",
				{"parenttype": "Contact", "parent": contact_name, "link_doctype": "Customer"},
				"link_name",
			)
	return {"is_internal": is_internal, "customer": customer}
