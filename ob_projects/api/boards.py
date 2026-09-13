import frappe


@frappe.whitelist()
def get_client_board(customer):
	if not frappe.has_permission("Customer", "read", customer):
		frappe.throw("Not permitted", frappe.PermissionError)

	project_names = frappe.get_all("Project", filters={"customer": customer}, pluck="name")
	if not project_names:
		return []

	return frappe.get_all(
		"Task",
		filters={"project": ["in", project_names]},
		fields=[
			"name",
			"subject",
			"project",
			"cycle_status",
			"bounce_count",
			"exp_end_date",
			"task_type",
			"context_module",
			"context_doctype",
			"context_record",
		],
		order_by="modified desc",
	)
