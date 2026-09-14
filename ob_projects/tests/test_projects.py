import frappe
from frappe.tests import IntegrationTestCase

from ob_projects.api.access import customer_for_user
from ob_projects.api.meta import get_board_meta, search
from ob_projects.api.projects import create_client, create_project, set_delivery_stage


class TestProjectAPIs(IntegrationTestCase):
	def test_create_client_with_contact_links_customer(self):
		email = f"client-{frappe.generate_hash(length=6)}@example.com"

		client = create_client("Northwind Traders", short_name="NWT", contact_name="Nina", contact_email=email)

		self.assertEqual(client["short_name"], "NWT")
		self.assertEqual(customer_for_user(email), client["name"])

	def test_create_project_defaults_owner_and_stage(self):
		client = create_client(f"Project Client {frappe.generate_hash(length=6)}")

		project = create_project("Rollout", client["name"])

		self.assertEqual(project["project_owner"], frappe.session.user)
		self.assertEqual(project["delivery_stage"], "Onboarding")

	def test_set_delivery_stage_validates_stage(self):
		client = create_client(f"Stage Client {frappe.generate_hash(length=6)}")
		project = create_project("Stage Project", client["name"])

		self.assertEqual(set_delivery_stage(project["name"], "UAT"), "UAT")
		self.assertRaises(frappe.ValidationError, set_delivery_stage, project["name"], "Somewhere")

	def test_meta_and_search_return_created_records(self):
		client = create_client(f"Searchable Zebra {frappe.generate_hash(length=6)}")

		meta = get_board_meta()
		self.assertIn("Report", meta["task_types"])
		self.assertIn(client["name"], [row.name for row in meta["customers"]])
		self.assertIn(client["name"], [row.name for row in search("Searchable Zebra")["customers"]])

	def test_outsider_cannot_create(self):
		outsider = frappe.get_doc(
			doctype="User", email="projects-outsider@example.com", first_name="Out", user_type="Website User", send_welcome_email=0
		).insert(ignore_permissions=True)

		original_user = frappe.session.user
		try:
			frappe.set_user(outsider.name)
			self.assertRaises(frappe.PermissionError, create_client, "Nope")
			self.assertRaises(frappe.PermissionError, get_board_meta)
		finally:
			frappe.set_user(original_user)
