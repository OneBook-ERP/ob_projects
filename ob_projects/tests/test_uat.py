import frappe
from frappe.tests import IntegrationTestCase

from ob_projects.api.uat import respond_to_uat


class TestRespondToUat(IntegrationTestCase):
	def _make_uat_entry(self, suffix=""):
		customer = frappe.get_doc(
			doctype="Customer", customer_name=f"UAT Response Test Customer{suffix}", customer_type="Company"
		).insert()
		project = frappe.get_doc(
			doctype="Project", project_name=f"UAT Response Test Project{suffix}", customer=customer.name
		).insert()
		task = frappe.get_doc(
			doctype="Task",
			subject=f"UAT Response Test Task{suffix}",
			project=project.name,
			cycle_status="UAT Queued",
		).insert()
		entry = frappe.get_doc(
			doctype="Client UAT Queue", project=project.name, customer=customer.name, task=task.name
		).insert()
		return entry

	def _make_client_user(self, customer, email):
		user = frappe.get_doc(
			doctype="User", email=email, first_name="Client", user_type="Website User", send_welcome_email=0
		).insert(ignore_permissions=True)
		contact = frappe.get_doc(doctype="Contact", first_name="Client")
		contact.append("email_ids", {"email_id": email, "is_primary": 1})
		contact.append("links", {"link_doctype": "Customer", "link_name": customer})
		contact.insert(ignore_permissions=True)
		return user

	def test_approve_sets_decision_and_metadata(self):
		entry = self._make_uat_entry(" Approved")

		result = respond_to_uat(entry.name, "Approved", client_comment="Looks good")

		self.assertEqual(result, "Approved")
		entry.reload()
		self.assertEqual(entry.client_decision, "Approved")
		self.assertEqual(entry.client_comment, "Looks good")
		self.assertEqual(entry.approved_by, frappe.session.user)
		self.assertIsNotNone(entry.approved_on)

	def test_approve_moves_task_to_client_approved_and_logs_client_role(self):
		entry = self._make_uat_entry(" Moves Task")

		respond_to_uat(entry.name, "Approved")

		self.assertEqual(frappe.db.get_value("Task", entry.task, "cycle_status"), "Client Approved")
		logs = frappe.get_all(
			"Task Cycle Log",
			filters={"task": entry.task},
			fields=["from_status", "to_status", "actor_role"],
			order_by="creation asc",
		)
		self.assertEqual(
			[(log.from_status, log.to_status) for log in logs],
			[("UAT Queued", "Client Review"), ("Client Review", "Client Approved")],
		)
		self.assertTrue(all(log.actor_role == "Client" for log in logs))

	def test_reject_bounces_task_back_to_in_progress(self):
		entry = self._make_uat_entry(" Rejected")

		respond_to_uat(entry.name, "Rejected", client_comment="Totals are wrong")

		task = frappe.get_doc("Task", entry.task)
		self.assertEqual(task.cycle_status, "In Progress")
		self.assertEqual(task.bounce_count, 1)
		self.assertEqual(task.last_rejection_reason, "Totals are wrong")

	def test_reject_without_comment_raises(self):
		entry = self._make_uat_entry(" No Comment")
		self.assertRaises(frappe.ValidationError, respond_to_uat, entry.name, "Rejected")

	def test_cannot_decide_twice(self):
		entry = self._make_uat_entry(" Twice")
		respond_to_uat(entry.name, "Approved")
		self.assertRaises(frappe.ValidationError, respond_to_uat, entry.name, "Approved")

	def test_invalid_decision_raises(self):
		entry = self._make_uat_entry(" Invalid")
		self.assertRaises(frappe.ValidationError, respond_to_uat, entry.name, "Maybe")

	def test_linked_client_user_can_sign_off(self):
		entry = self._make_uat_entry(" Client User")
		client = self._make_client_user(entry.customer, "uat-client-signoff@example.com")

		original_user = frappe.session.user
		try:
			frappe.set_user(client.name)
			self.assertEqual(respond_to_uat(entry.name, "Approved"), "Approved")
		finally:
			frappe.set_user(original_user)

	def test_raises_permission_error_when_user_lacks_read_permission(self):
		entry = self._make_uat_entry(" Permission")
		test_user = frappe.get_doc(
			doctype="User",
			email="uat-response-noperm@example.com",
			first_name="No Perm",
			send_welcome_email=0,
		).insert(ignore_permissions=True)

		original_user = frappe.session.user
		try:
			frappe.set_user(test_user.email)
			self.assertRaises(frappe.PermissionError, respond_to_uat, entry.name, "Approved")
		finally:
			frappe.set_user(original_user)
