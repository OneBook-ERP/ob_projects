import frappe
from frappe.tests import IntegrationTestCase

from ob_projects.api.lifecycle import transition_task


class TestTransitionTask(IntegrationTestCase):
	def _make_task(self, project_owner=None, **kwargs):
		project_name = f"Lifecycle Test Project {frappe.generate_hash(length=8)}"
		customer_name = f"Lifecycle Test Customer {frappe.generate_hash(length=8)}"
		customer = frappe.get_doc(
			doctype="Customer", customer_name=customer_name, customer_type="Company"
		).insert()
		project = frappe.get_doc(
			doctype="Project", project_name=project_name, project_owner=project_owner, customer=customer.name
		).insert()
		defaults = dict(doctype="Task", subject="Lifecycle Test Task", project=project.name)
		defaults.update(kwargs)
		return frappe.get_doc(defaults).insert()

	def test_advances_to_legal_next_status(self):
		task = self._make_task()
		self.assertEqual(task.cycle_status, "Created")

		result = transition_task(task.name, "Assigned")

		self.assertEqual(result, "Assigned")
		task.reload()
		self.assertEqual(task.cycle_status, "Assigned")

	def test_illegal_transition_raises(self):
		task = self._make_task()
		self.assertRaises(frappe.ValidationError, transition_task, task.name, "Owner Review")

	def test_reject_without_reason_raises(self):
		task = self._make_task(cycle_status="Owner Review")
		self.assertRaises(frappe.ValidationError, transition_task, task.name, "Owner Rejected")

	def test_reject_increments_bounce_and_resolves_to_in_progress(self):
		task = self._make_task(cycle_status="Owner Review")

		result = transition_task(task.name, "Owner Rejected", reason="Needs more detail")

		self.assertEqual(result, "In Progress")
		task.reload()
		self.assertEqual(task.cycle_status, "In Progress")
		self.assertEqual(task.bounce_count, 1)
		self.assertEqual(task.last_rejection_reason, "Needs more detail")
		self.assertEqual(task.last_rejection_by, frappe.session.user)
		self.assertEqual(task.needs_clarification, 0)

		logs = frappe.get_all(
			"Task Cycle Log",
			filters={"task": task.name},
			fields=["from_status", "to_status"],
			order_by="timestamp asc",
		)
		self.assertEqual(len(logs), 2)
		self.assertEqual((logs[0]["from_status"], logs[0]["to_status"]), ("Owner Review", "Owner Rejected"))
		self.assertEqual((logs[1]["from_status"], logs[1]["to_status"]), ("Owner Rejected", "In Progress"))

	def test_needs_clarification_set_at_second_bounce(self):
		task = self._make_task(cycle_status="Owner Review", bounce_count=1)

		transition_task(task.name, "Owner Rejected", reason="Still not right")

		task.reload()
		self.assertEqual(task.bounce_count, 2)
		self.assertEqual(task.needs_clarification, 1)

	def test_raises_permission_error_without_task_write_permission(self):
		test_user = frappe.get_doc(
			doctype="User",
			email="lifecycle-noperm@example.com",
			first_name="No Perm",
			send_welcome_email=0,
		).insert(ignore_permissions=True)

		task = self._make_task()
		original_user = frappe.session.user
		try:
			frappe.set_user(test_user.email)
			self.assertRaises(frappe.PermissionError, transition_task, task.name, "Assigned")
		finally:
			frappe.set_user(original_user)

	def test_actor_role_recorded_as_project_owner(self):
		# Task.project_owner is fetch_from project.project_owner, so the owner must be
		# set on the Project (not the Task) for it to actually stick on the Task.
		task = self._make_task(project_owner=frappe.session.user, cycle_status="Owner Review")
		self.assertEqual(task.project_owner, frappe.session.user)

		transition_task(task.name, "Owner Rejected", reason="Needs more detail")

		logs = frappe.get_all(
			"Task Cycle Log",
			filters={"task": task.name},
			fields=["actor_role"],
			order_by="timestamp asc",
		)
		self.assertEqual(len(logs), 2)
		self.assertEqual(logs[0]["actor_role"], "Project Owner")
		self.assertEqual(logs[1]["actor_role"], "Project Owner")

	def test_uat_queued_creates_client_uat_queue_entry(self):
		task = self._make_task(cycle_status="Owner Review")

		transition_task(task.name, "UAT Queued")

		# Verify Client UAT Queue entry was created
		uat_entries = frappe.get_all(
			"Client UAT Queue",
			filters={"task": task.name, "client_decision": "Pending"},
		)
		self.assertEqual(len(uat_entries), 1)
		entry = frappe.get_doc("Client UAT Queue", uat_entries[0].name)
		self.assertEqual(entry.task, task.name)
		self.assertEqual(entry.project, task.project)
		self.assertEqual(entry.client_decision, "Pending")

	def test_approve_from_submitted_for_review_auto_promotes_through_owner_review(self):
		task = self._make_task(cycle_status="Submitted for Review")

		result = transition_task(task.name, "UAT Queued")

		self.assertEqual(result, "UAT Queued")
		task.reload()
		self.assertEqual(task.cycle_status, "UAT Queued")

		logs = frappe.get_all(
			"Task Cycle Log",
			filters={"task": task.name},
			fields=["from_status", "to_status"],
			order_by="timestamp asc",
		)
		self.assertEqual(len(logs), 2)
		self.assertEqual(
			(logs[0]["from_status"], logs[0]["to_status"]), ("Submitted for Review", "Owner Review")
		)
		self.assertEqual((logs[1]["from_status"], logs[1]["to_status"]), ("Owner Review", "UAT Queued"))

		uat_entries = frappe.get_all(
			"Client UAT Queue", filters={"task": task.name, "client_decision": "Pending"}
		)
		self.assertEqual(len(uat_entries), 1)

	def test_reject_from_submitted_for_review_auto_promotes_through_owner_review(self):
		task = self._make_task(cycle_status="Submitted for Review")

		result = transition_task(task.name, "Owner Rejected", reason="Needs more detail")

		self.assertEqual(result, "In Progress")
		task.reload()
		self.assertEqual(task.cycle_status, "In Progress")
		self.assertEqual(task.bounce_count, 1)

		logs = frappe.get_all(
			"Task Cycle Log",
			filters={"task": task.name},
			fields=["from_status", "to_status"],
			order_by="timestamp asc",
		)
		self.assertEqual(len(logs), 3)
		self.assertEqual(
			(logs[0]["from_status"], logs[0]["to_status"]), ("Submitted for Review", "Owner Review")
		)
		self.assertEqual((logs[1]["from_status"], logs[1]["to_status"]), ("Owner Review", "Owner Rejected"))
		self.assertEqual((logs[2]["from_status"], logs[2]["to_status"]), ("Owner Rejected", "In Progress"))

	def test_uat_queued_does_not_create_duplicate_entries(self):
		task = self._make_task(cycle_status="Owner Review")

		# First transition to UAT Queued
		transition_task(task.name, "UAT Queued")

		# Manually move task back to Owner Review to test duplicate guard
		task = frappe.get_doc("Task", task.name)
		task.cycle_status = "Owner Review"
		task.save(ignore_permissions=True)

		# Transition again - should not create duplicate
		transition_task(task.name, "UAT Queued")

		uat_entries = frappe.get_all(
			"Client UAT Queue",
			filters={"task": task.name, "client_decision": "Pending"},
		)
		self.assertEqual(len(uat_entries), 1)

	def test_client_approved_can_be_closed_by_owner(self):
		task = self._make_task(cycle_status="Client Approved")

		self.assertEqual(transition_task(task.name, "Closed"), "Closed")
		task.reload()
		self.assertEqual(task.status, "Completed")

	def test_client_statuses_cannot_be_set_through_transition_task(self):
		task = self._make_task(cycle_status="UAT Queued")
		self.assertRaises(frappe.PermissionError, transition_task, task.name, "Client Review")
		self.assertRaises(frappe.PermissionError, transition_task, task.name, "Client Approved")

	def test_team_member_cannot_approve_their_own_work(self):
		member = frappe.get_doc(
			doctype="User", email="lifecycle-member@example.com", first_name="Member", send_welcome_email=0
		).insert(ignore_permissions=True)
		member.add_roles("Projects User")
		task = self._make_task(project_owner="Administrator", cycle_status="Owner Review")

		original_user = frappe.session.user
		try:
			frappe.set_user(member.name)
			self.assertRaises(frappe.PermissionError, transition_task, task.name, "UAT Queued")
			self.assertRaises(frappe.PermissionError, transition_task, task.name, "Owner Rejected", "no")
		finally:
			frappe.set_user(original_user)

	def test_uat_queued_without_client_project_raises(self):
		# Every task has a project now; this one has no client to send it to.
		project = frappe.get_doc(doctype="Project", project_name=f"No Client {frappe.generate_hash(length=6)}").insert().name
		task = frappe.get_doc(doctype="Task", subject="No client", project=project, cycle_status="Owner Review").insert()
		self.assertRaises(frappe.ValidationError, transition_task, task.name, "UAT Queued")
