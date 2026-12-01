import frappe
from frappe import _
from frappe.utils import now_datetime, today

from frappe.desk.form import assign_to

from ob_projects.api.access import is_project_owner
from ob_projects.api.parts import is_part, open_parts
from ob_projects.api.concurrency import retry_on_conflict
from ob_projects.notifications import notify_transition

ADJACENCY = {
	"Created": ["Assigned"],
	"Assigned": ["In Progress"],
	"In Progress": ["Submitted for Review"],
	"Submitted for Review": ["Owner Review"],
	"Owner Review": ["UAT Queued", "Owner Rejected"],
	"UAT Queued": ["Client Review"],
	"Client Review": ["Client Approved", "Client Rejected"],
	"Client Approved": ["Closed"],
}

# Moves that pass judgement on someone's work. Only the project owner (or a
# System Manager) may make them — otherwise a team member could approve their
# own task straight past review.
OWNER_ONLY_STATUSES = {"UAT Queued", "Owner Rejected", "Closed"}

# Moves only the client makes, through ob_projects.api.uat.respond_to_uat.
CLIENT_ONLY_STATUSES = {"Client Review", "Client Approved", "Client Rejected"}

REJECTION_STATUSES = {"Owner Rejected", "Client Rejected"}

# Owner Queue lists tasks still at "Submitted for Review" and the client portal
# lists tasks still at "UAT Queued". Rather than make the owner click "Start
# review" (or the client "Start UAT") first, the intermediate hop is taken
# implicitly and logged as its own Cycle Log row, so the audit trail still
# shows both hops.
IMPLICIT_HOPS = {
	("Submitted for Review", "UAT Queued"): "Owner Review",
	("Submitted for Review", "Owner Rejected"): "Owner Review",
	("UAT Queued", "Client Approved"): "Client Review",
	("UAT Queued", "Client Rejected"): "Client Review",
}

_APPROVE = {"to_status": "UAT Queued", "label": "Approve & send to client", "tone": "success"}
_SEND_BACK = {"to_status": "Owner Rejected", "label": "Send back", "tone": "danger", "requires_reason": True}

# The actions a team member is offered in the task drawer, by current status.
INTERNAL_ACTIONS = {
	"Assigned": [{"to_status": "In Progress", "label": "Start work"}],
	"In Progress": [{"to_status": "Submitted for Review", "label": "Submit for review"}],
	"Submitted for Review": [_APPROVE, _SEND_BACK],
	"Owner Review": [_APPROVE, _SEND_BACK],
	"Client Approved": [{"to_status": "Closed", "label": "Close task", "tone": "success"}],
}


@frappe.whitelist(methods=["POST"])
@retry_on_conflict
def transition_task(task_name, to_status, reason=None, attachments=None):
	return _transition(task_name, to_status, reason, attachments)


@frappe.whitelist(methods=["POST"])
@retry_on_conflict
def start_work(task_name):
	"""Start work, and the work is put where it will happen: the person starting
	it is put on the task, and it goes into their day for as long as its size
	says, at the next free stretch."""
	from ob_projects.api.blocks import _ensure_assigned, place_in_day

	if not frappe.has_permission("Task", "write", task_name):
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	_ensure_assigned(task_name, frappe.session.user)
	task = frappe.get_doc("Task", task_name)
	if task.cycle_status == "Created" and not _is_short(task):
		# Being put on it is what makes client work startable.
		apply_transition(task, "Assigned", actor_role=_actor_role(task))
	status = _transition(task_name, "In Progress")
	block = place_in_day(task_name, frappe.session.user)
	return {"status": status, "block": block}


def _transition(task_name, to_status, reason=None, attachments=None):
	if not frappe.has_permission("Task", "write", task_name):
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	if to_status in CLIENT_ONLY_STATUSES:
		frappe.throw(_("Only the client can record a UAT decision."), frappe.PermissionError)

	task = frappe.get_doc("Task", task_name)
	# Finishing your own piece of work is not an owner's call; closing client work is.
	if to_status in OWNER_ONLY_STATUSES and not _is_short(task) and not is_project_owner(task):
		frappe.throw(
			_("Only the project owner can move a task to {0}.").format(to_status),
			frappe.PermissionError,
		)
	return apply_transition(task, to_status, reason, actor_role=_actor_role(task), attachments=attachments)


# Work with no client at the end of it — a part of a split task, an owner's
# review task, or anything on an internal project — is started and finished,
# and that is all. Review, UAT and
# sign-off belong to client work.
SHORT_ACTIONS = {
	"Created": [{"to_status": "In Progress", "label": "Start work"}],
	"Assigned": [{"to_status": "In Progress", "label": "Start work"}],
	"In Progress": [{"to_status": "Closed", "label": "Mark done", "tone": "success"}],
}

# Putting someone on a task moves it to Assigned without anyone pressing a button,
# so the moves allowed are wider than the buttons offered.
SHORT_FLOW = {
	"Created": ["Assigned", "In Progress"],
	"Assigned": ["In Progress"],
	"In Progress": ["Closed"],
}


def apply_transition(task, to_status, reason=None, actor_role="Team Member", attachments=None):
	"""Move `task` to `to_status`, enforcing ADJACENCY and writing the Cycle Log.

	`attachments` are files already uploaded by the caller — the screenshots that
	came with a send-back. Performs no permission check: callers decide who may
	make the move.
	"""
	if _is_short(task):
		return _move_short(task, to_status, actor_role)

	if to_status == "Submitted for Review":
		still_open = open_parts(task.name)
		if still_open:
			frappe.throw(
				_("{0} of this task's parts are still open. They finish before it goes for review.").format(
					len(still_open)
				)
			)

	current_status = _take_implicit_hop(task, task.cycle_status, to_status, actor_role)

	if to_status not in ADJACENCY.get(current_status, []):
		frappe.throw(_("A task can't move from {0} to {1}.").format(current_status, to_status))

	if to_status in REJECTION_STATUSES:
		return _reject(task, current_status, to_status, reason, actor_role, attachments)

	if to_status == "Submitted for Review":
		_open_review_task(task)
	if to_status == "UAT Queued":
		_queue_for_uat(task)
	if to_status == "UAT Queued":
		_finish_review_tasks(task)
	if to_status == "Closed":
		task.status = "Completed"
		task.completed_by = frappe.session.user
		task.completed_on = today()

	task.cycle_status = to_status
	task.save(ignore_permissions=True)
	_log_transition(task.name, current_status, to_status, actor_role, reason, attachments)
	notify_transition(task, to_status, reason)
	return task.cycle_status


def _open_review_task(task):
	"""Reviewing is work too. The owner gets their own task for it, so the review
	shows in their day and its time is logged like anything else. Each round of
	review gets a fresh one; a review task never asks for a review of its own."""
	settings = frappe.get_cached_doc("OB Projects Settings")
	if not settings.create_review_tasks or task.get("ob_review_for") or not task.project_owner:
		return
	if _is_short(task):
		return

	review = frappe.get_doc(
		doctype="Task",
		subject=_("Review: {0}").format(task.subject),
		project=task.project,
		ob_review_for=task.name,
		task_size=settings.review_task_size or None,
		# No due date: the original's is the builder's deadline, and copied across it
		# made every review of late work arrive already overdue.
		priority=task.priority,
		cycle_status="Assigned",
	)
	review.insert(ignore_permissions=True)
	assign_to.add(
		{
			"assign_to": [task.project_owner],
			"doctype": "Task",
			"name": review.name,
			"description": review.subject,
		}
	)
	_log_transition(review.name, "Created", "Assigned", "System", _("Review of {0}").format(task.name))
	return review


def _finish_review_tasks(task):
	"""The decision is made, so the owner's review task is done with."""
	for name in frappe.get_all(
		"Task", filters={"ob_review_for": task.name, "cycle_status": ["!=", "Closed"]}, pluck="name"
	):
		review = frappe.get_doc("Task", name)
		previous = review.cycle_status
		review.update(
			{
				"cycle_status": "Closed",
				"status": "Completed",
				"completed_by": frappe.session.user,
				"completed_on": today(),
			}
		)
		review.save(ignore_permissions=True)
		_log_transition(name, previous, "Closed", "System", _("Review finished on {0}").format(task.name))


# Long-flow states with no way out on an internal project.
LONG_FLOW_ONLY = ["Submitted for Review", "Owner Review", "Owner Rejected", "UAT Queued", "Client Review", "Client Rejected"]


def settle_for_short_flow(project):
	"""An internal project has no review or client stage. Its tasks there go back
	to In Progress for their assignee, and the review tasks and pending UAT around
	them close. Returns the tasks moved."""
	moved = frappe.get_all(
		"Task",
		filters={"project": project, "cycle_status": ["in", LONG_FLOW_ONLY], "ob_review_for": ["is", "not set"]},
		pluck="name",
	)
	for name in moved:
		task = frappe.get_doc("Task", name)
		previous = task.cycle_status
		task.cycle_status = "In Progress"
		task.save(ignore_permissions=True)
		_log_transition(name, previous, "In Progress", "System", _("The project became internal"))

	reviewed = frappe.get_all(
		"Task",
		filters={"project": project, "ob_review_for": ["is", "set"], "cycle_status": ["!=", "Closed"]},
		pluck="ob_review_for",
		distinct=True,
	)
	for name in reviewed:
		_finish_review_tasks(frappe._dict(name=name))
	frappe.db.delete("Client UAT Queue", {"project": project, "client_decision": "Pending"})
	return moved


def _is_short(task):
	"""Parts, review tasks, and anything on an internal project skip review and
	the client. A review task is the owner's own check: doing it is the review,
	so it has nothing to submit and nothing to show a client."""
	if is_part(task) or task.get("ob_review_for"):
		return True
	return bool(task.project) and frappe.db.get_value("Project", task.project, "engagement") == "Internal"


def _move_short(task, to_status, actor_role):
	"""Start it, finish it."""
	current_status = task.cycle_status
	if to_status not in SHORT_FLOW.get(current_status, []):
		frappe.throw(_("This task can't move from {0} to {1}.").format(current_status, to_status))

	if to_status == "Closed":
		task.status = "Completed"
		task.completed_by = frappe.session.user
		task.completed_on = today()
	task.cycle_status = to_status
	task.save(ignore_permissions=True)
	_log_transition(task.name, current_status, to_status, actor_role, None)

	if to_status == "In Progress" and is_part(task):
		_start_umbrella(task.parent_task)
	return task.cycle_status


def _start_umbrella(parent_name):
	"""The first part to start puts the whole task in progress."""
	parent = frappe.get_doc("Task", parent_name)
	if parent.cycle_status not in ("Created", "Assigned"):
		return
	previous = parent.cycle_status
	parent.cycle_status = "In Progress"
	parent.save(ignore_permissions=True)
	_log_transition(parent.name, previous, "In Progress", "System", _("A part started"))


def allowed_transitions(task, user=None):
	user = user or frappe.session.user
	if not frappe.has_permission("Task", "write", task, user=user):
		return []
	if _is_short(task):
		actions = SHORT_ACTIONS.get(task.cycle_status, [])
		if not is_part(task):
			return actions
		# Finishing one piece of shared work says so; finishing our own is plainer.
		return [
			{**action, "label": _("My part is done")} if action["to_status"] == "Closed" else action
			for action in actions
		]
	return [
		action
		for action in INTERNAL_ACTIONS.get(task.cycle_status, [])
		if action["to_status"] not in OWNER_ONLY_STATUSES or is_project_owner(task, user)
	]


def actor_role_for(task):
	return _actor_role(task)


def _actor_role(task):
	return "Project Owner" if frappe.session.user == task.project_owner else "Team Member"


def _take_implicit_hop(task, current_status, to_status, actor_role):
	hop = IMPLICIT_HOPS.get((current_status, to_status))
	if not hop:
		return current_status
	_log_transition(task.name, current_status, hop, actor_role, None)
	return hop


def _reject(task, current_status, to_status, reason, actor_role, attachments=None):
	if not (reason or "").strip():
		frappe.throw(_("A reason is required to reject a task"))

	# The screenshots belong to the send-back, not to the move back to In Progress:
	# this is the row the assignee reads to see what was wrong.
	_log_transition(task.name, current_status, to_status, actor_role, reason, attachments)

	# A rejection never rests: the task goes straight back to the assignee.
	task.bounce_count = (task.bounce_count or 0) + 1
	task.last_rejection_reason = reason
	task.last_rejection_by = frappe.session.user
	# Twice bounced means the requirement itself is unclear. Never clear a flag
	# someone raised by hand, though.
	if task.bounce_count >= 2:
		task.needs_clarification = 1
	task.cycle_status = "In Progress"
	task.save(ignore_permissions=True)

	if to_status == "Owner Rejected":
		_finish_review_tasks(task)

	_log_transition(task.name, to_status, "In Progress", actor_role, None)
	notify_transition(task, to_status, reason)
	return task.cycle_status


def _queue_for_uat(task):
	if frappe.db.exists("Client UAT Queue", {"task": task.name, "client_decision": "Pending"}):
		return
	customer = frappe.db.get_value("Project", task.project, "customer") if task.project else None
	if not customer:
		frappe.throw(_("Link this task to a client project before sending it for UAT."))
	frappe.get_doc(
		doctype="Client UAT Queue",
		project=task.project,
		customer=customer,
		task=task.name,
	).insert(ignore_permissions=True)


def _log_transition(task_name, from_status, to_status, actor_role, reason, attachments=None):
	log = frappe.get_doc(
		doctype="Task Cycle Log",
		task=task_name,
		from_status=from_status,
		to_status=to_status,
		actor=frappe.session.user,
		actor_role=actor_role,
		reason=reason,
		timestamp=now_datetime(),
	).insert(ignore_permissions=True)
	_keep_attachments(log.name, attachments)
	return log.name


def _keep_attachments(log_name, attachments):
	"""Re-home files the caller uploaded onto the log row they explain.

	The frontend has to upload before the row exists, so the files arrive
	unattached and are moved here. Only the uploader's own loose files can be
	moved, or anyone could re-home someone else's attachment by passing its name.
	"""
	names = frappe.parse_json(attachments) if isinstance(attachments, str) else (attachments or [])
	for name in names:
		file = frappe.db.get_value(
			"File", name, ["name", "owner", "attached_to_name"], as_dict=True
		)
		if not file or file.owner != frappe.session.user or file.attached_to_name:
			continue
		frappe.db.set_value(
			"File",
			name,
			{"attached_to_doctype": "Task Cycle Log", "attached_to_name": log_name, "is_private": 1},
			update_modified=False,
		)


def attachments_for_logs(log_names):
	"""The files attached to each of these log rows, newest last."""
	if not log_names:
		return {}
	found = {}
	for file in frappe.get_all(
		"File",
		filters={"attached_to_doctype": "Task Cycle Log", "attached_to_name": ["in", list(log_names)]},
		fields=["name", "file_name", "file_url", "attached_to_name", "is_private"],
		order_by="creation asc",
	):
		found.setdefault(file.attached_to_name, []).append(file)
	return found
