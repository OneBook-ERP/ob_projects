import frappe
from frappe import _
from frappe.utils import now_datetime

from ob_projects.api.access import customer_for_user, is_system_manager
from ob_projects.api.concurrency import retry_on_conflict
from ob_projects.api.lifecycle import apply_transition


@frappe.whitelist(methods=["POST"])
@retry_on_conflict
def respond_to_uat(name, client_decision, client_comment=None):
	if client_decision not in ("Approved", "Rejected"):
		frappe.throw(_("client_decision must be 'Approved' or 'Rejected'"))

	entry = frappe.get_doc("Client UAT Queue", name)
	# Sign-off must come from the client: a user whose Contact is linked to
	# this customer. A generic Customer read permission is not enough — several
	# internal sales and accounts roles hold it.
	if customer_for_user() != entry.customer and not is_system_manager():
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	if entry.client_decision != "Pending":
		frappe.throw(_("This task has already been {0}.").format(entry.client_decision.lower()))
	if client_decision == "Rejected" and not (client_comment or "").strip():
		frappe.throw(_("Tell the team what needs to change before sending this back."))

	task = frappe.get_doc("Task", entry.task)
	to_status = "Client Approved" if client_decision == "Approved" else "Client Rejected"
	apply_transition(task, to_status, reason=client_comment, actor_role="Client")

	entry.client_decision = client_decision
	entry.client_comment = client_comment
	entry.approved_by = frappe.session.user
	entry.approved_on = now_datetime()
	entry.save(ignore_permissions=True)
	return entry.client_decision
