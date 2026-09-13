import frappe
from frappe.tests import IntegrationTestCase

# Ignore dependencies that have issues loading test modules
IGNORE_TEST_RECORD_DEPENDENCIES = ["Project", "Customer", "Task", "User"]


class TestClientUATQueue(IntegrationTestCase):
	def test_create_uat_queue_entry(self):
		customer = frappe.get_doc(
			doctype="Customer", customer_name="UAT Test Customer", customer_type="Company"
		).insert()
		project = frappe.get_doc(
			doctype="Project", project_name="UAT Test Project", customer=customer.name
		).insert()
		task = frappe.get_doc(
			doctype="Task", subject="UAT Test Task", project=project.name
		).insert()

		entry = frappe.get_doc(
			doctype="Client UAT Queue",
			project=project.name,
			customer=customer.name,
			task=task.name,
		).insert()

		self.assertTrue(entry.name.startswith("UAT-"))
		self.assertEqual(entry.client_decision, "Pending")
