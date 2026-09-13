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
			doctype="Task", subject=f"UAT Response Test Task{suffix}", project=project.name
		).insert()
		entry = frappe.get_doc(
			doctype="Client UAT Queue", project=project.name, customer=customer.name, task=task.name
		).insert()
		return entry

	def test_approve_sets_decision_and_metadata(self):
		entry = self._make_uat_entry(" Approved")

		result = respond_to_uat(entry.name, "Approved", client_comment="Looks good")

		self.assertEqual(result, "Approved")
		entry.reload()
		self.assertEqual(entry.client_decision, "Approved")
		self.assertEqual(entry.client_comment, "Looks good")
		self.assertEqual(entry.approved_by, frappe.session.user)
		self.assertIsNotNone(entry.approved_on)

	def test_invalid_decision_raises(self):
		entry = self._make_uat_entry(" Invalid")
		self.assertRaises(frappe.ValidationError, respond_to_uat, entry.name, "Maybe")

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
