import frappe
from frappe import _
from frappe.utils import flt

from ob_projects.api.access import assert_internal
from ob_projects.api.concurrency import retry_on_conflict
from ob_projects.api.client_access import grant_client_access


@frappe.whitelist(methods=["POST"])
def create_project(
	project_name,
	customer,
	project_owner=None,
	delivery_stage=None,
	expected_end_date=None,
	estimated_hours=None,
	ob_team=None,
	engagement=None,
):
	assert_internal()
	if not frappe.has_permission("Project", "create"):
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	project_name = (project_name or "").strip()
	if not project_name:
		frappe.throw(_("Give the project a name."))
	if not customer and (engagement or "Client Project") == "Client Project":
		frappe.throw(_("Pick the client this project is for, or make it an internal project."))

	project = frappe.get_doc(
		doctype="Project",
		project_name=project_name,
		customer=customer,
		project_owner=project_owner or frappe.session.user,
		delivery_stage=delivery_stage or "Onboarding",
		expected_end_date=expected_end_date or None,
		estimated_hours=flt(estimated_hours) or 0,
		ob_team=ob_team or None,
		# Work without a client is ours: it is started and finished, not signed off.
		engagement=engagement or ("Client Project" if customer else "Internal"),
	).insert()
	return project.as_dict(no_default_fields=False)


@frappe.whitelist(methods=["POST"])
def create_client(customer_name, short_name=None, contact_name=None, contact_email=None, invite=False):
	assert_internal()
	if not frappe.has_permission("Customer", "create"):
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	customer_name = (customer_name or "").strip()
	if not customer_name:
		frappe.throw(_("Give the client a name."))

	customer = frappe.get_doc(
		doctype="Customer",
		customer_name=customer_name,
		customer_type="Company",
		short_name=(short_name or "").strip() or None,
	).insert()

	access = None
	if (contact_email or "").strip():
		access = grant_client_access(
			customer.name, contact_email, contact_name, create_login=bool(frappe.parse_json(invite))
		)

	return {
		"name": customer.name,
		"customer_name": customer.customer_name,
		"short_name": customer.short_name,
		"access": access,
	}


@frappe.whitelist(methods=["POST"])
@retry_on_conflict
def set_delivery_stage(project, delivery_stage):
	assert_internal()
	doc = frappe.get_doc("Project", project)
	if not frappe.has_permission("Project", "write", doc):
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	stages = frappe.get_meta("Project").get_field("delivery_stage").options.split("\n")
	if delivery_stage not in stages:
		frappe.throw(_("{0} isn't a delivery stage.").format(delivery_stage))
	doc.delivery_stage = delivery_stage
	doc.save()
	return doc.delivery_stage
