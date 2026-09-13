import frappe
from frappe.utils import now_datetime


@frappe.whitelist(methods=["POST"])
def respond_to_uat(name, client_decision, client_comment=None):
	if client_decision not in ("Approved", "Rejected"):
		frappe.throw("client_decision must be 'Approved' or 'Rejected'")

	entry = frappe.get_doc("Client UAT Queue", name)
	if not frappe.has_permission("Customer", "read", entry.customer):
		frappe.throw("Not permitted", frappe.PermissionError)

	entry.client_decision = client_decision
	entry.client_comment = client_comment
	entry.approved_by = frappe.session.user
	entry.approved_on = now_datetime()
	entry.save(ignore_permissions=True)
	return entry.client_decision
