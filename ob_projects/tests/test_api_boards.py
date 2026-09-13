import frappe
from frappe.tests import IntegrationTestCase

from ob_projects.api.boards import get_client_board


class TestBoardAPIs(IntegrationTestCase):
	def test_returns_tasks_for_customers_projects_only(self):
		customer = frappe.get_doc(
			doctype="Customer", customer_name="Board Test Customer", customer_type="Company"
		).insert()
		other_customer = frappe.get_doc(
			doctype="Customer", customer_name="Other Board Customer", customer_type="Company"
		).insert()

		project = frappe.get_doc(
			doctype="Project", project_name="Board Test Project", customer=customer.name
		).insert()
		other_project = frappe.get_doc(
			doctype="Project", project_name="Other Board Project", customer=other_customer.name
		).insert()

		task = frappe.get_doc(
			doctype="Task", subject="Board Test Task", project=project.name
		).insert()
		frappe.get_doc(
			doctype="Task", subject="Other Board Task", project=other_project.name
		).insert()

		result = get_client_board(customer=customer.name)

		names = [row["name"] for row in result]
		self.assertIn(task.name, names)
		self.assertEqual(len(result), 1)

	def test_returns_empty_list_when_customer_has_no_projects(self):
		customer = frappe.get_doc(
			doctype="Customer", customer_name="No Project Customer", customer_type="Company"
		).insert()
		self.assertEqual(get_client_board(customer=customer.name), [])
