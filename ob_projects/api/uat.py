import frappe
from frappe import _
from frappe.utils import get_fullname, now_datetime

from ob_projects.api.access import customer_for_user, is_project_owner, is_system_manager
from ob_projects.api.concurrency import retry_on_conflict
from ob_projects.api.lifecycle import apply_transition


@frappe.whitelist(methods=["POST"])
@retry_on_conflict
def respond_to_uat(name, client_decision, client_comment=None, attachments=None):
	if client_decision not in ("Approved", "Rejected"):
		frappe.throw(_("client_decision must be 'Approved' or 'Rejected'"))

	entry = frappe.get_doc("Client UAT Queue", name)
	task = frappe.get_doc("Task", entry.task)
	# Sign-off comes from the client: a user whose Contact is linked to this
	# customer. A generic Customer read permission is not enough — several
	# internal sales and accounts roles hold it. The project owner may also
	# record a decision the client gave them elsewhere, which is marked as such.
	from_client = customer_for_user() == entry.customer
	for_client = not from_client and (is_project_owner(task) or is_system_manager())
	if not (from_client or for_client):
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	if entry.client_decision != "Pending":
		frappe.throw(_("This task has already been {0}.").format(entry.client_decision.lower()))
	if client_decision == "Rejected" and not (client_comment or "").strip():
		frappe.throw(_("Tell the team what needs to change before sending this back."))

	to_status = "Client Approved" if client_decision == "Approved" else "Client Rejected"
	reason = client_comment
	if for_client:
		recorded = _("Recorded by {0} on the client's behalf").format(get_fullname(frappe.session.user))
		reason = f"{client_comment}\n\n{recorded}" if (client_comment or "").strip() else recorded
	apply_transition(
		task,
		to_status,
		reason=reason,
		actor_role="Project Owner" if for_client else "Client",
		attachments=attachments,
	)

	entry.client_decision = client_decision
	entry.client_comment = client_comment
	entry.decided_for_client = 1 if for_client else 0
	entry.approved_by = frappe.session.user
	entry.approved_on = now_datetime()
	entry.save(ignore_permissions=True)
	return entry.client_decision
