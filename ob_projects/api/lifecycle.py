import frappe
from frappe.utils import now_datetime

ADJACENCY = {
	"Created": ["Assigned"],
	"Assigned": ["In Progress"],
	"In Progress": ["Submitted for Review"],
	"Submitted for Review": ["Owner Review"],
	"Owner Review": ["UAT Queued", "Owner Rejected"],
}


@frappe.whitelist(methods=["POST"])
def transition_task(task_name, to_status, reason=None):
	if not frappe.has_permission("Task", "write", task_name):
		frappe.throw("Not permitted", frappe.PermissionError)

	task = frappe.get_doc("Task", task_name)
	current_status = task.cycle_status
	legal_next = ADJACENCY.get(current_status, [])
	if to_status not in legal_next:
		frappe.throw(f"Cannot transition from {current_status} to {to_status}")

	actor_role = "Project Owner" if frappe.session.user == task.project_owner else "Team Member"

	if to_status == "UAT Queued":
		# Note: This transition only checks Task write permission, not that the caller is the task's
		# project_owner. Any team member with write access can currently self-approve past owner review.
		# This is a known authorization gap deferred to Phase 3.
		# Guard against duplicate: only create if no Pending entry exists for this task
		if not frappe.db.exists("Client UAT Queue", {"task": task_name, "client_decision": "Pending"}):
			customer = frappe.db.get_value("Project", task.project, "customer")
			frappe.get_doc(
				doctype="Client UAT Queue",
				project=task.project,
				customer=customer,
				task=task_name,
			).insert(ignore_permissions=True)

	if to_status == "Owner Rejected":
		if not reason:
			frappe.throw("A reason is required to reject a task")

		_log_transition(task_name, current_status, "Owner Rejected", actor_role, reason)

		task.bounce_count = (task.bounce_count or 0) + 1
		task.last_rejection_reason = reason
		task.last_rejection_by = frappe.session.user
		task.needs_clarification = 1 if task.bounce_count >= 2 else 0
		task.cycle_status = "In Progress"
		task.save(ignore_permissions=True)

		_log_transition(task_name, "Owner Rejected", "In Progress", actor_role, None)
		return task.cycle_status

	task.cycle_status = to_status
	task.save(ignore_permissions=True)
	_log_transition(task_name, current_status, to_status, actor_role, reason)
	return task.cycle_status


def _log_transition(task_name, from_status, to_status, actor_role, reason):
	frappe.get_doc(
		doctype="Task Cycle Log",
		task=task_name,
		from_status=from_status,
		to_status=to_status,
		actor=frappe.session.user,
		actor_role=actor_role,
		reason=reason,
		timestamp=now_datetime(),
	).insert(ignore_permissions=True)
