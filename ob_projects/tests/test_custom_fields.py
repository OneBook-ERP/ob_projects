import frappe
from frappe.tests import IntegrationTestCase


class TestCustomFields(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		# Ensure a default company exists for tests that create Projects
		if not frappe.db.exists("Company", "_Test Company"):
			frappe.get_doc({
				"doctype": "Company",
				"company_name": "_Test Company",
				"abbr": "TC",
				"default_currency": "USD"
			}).insert(ignore_permissions=True)

	def test_task_custom_fields_exist(self):
		meta = frappe.get_meta("Task")
		for fieldname in (
			"project_owner",
			"cycle_status",
			"bounce_count",
			"last_rejection_reason",
			"last_rejection_by",
			"needs_clarification",
			"planned_date",
			"planned_start",
			"planned_end",
			"context_module",
			"context_doctype",
			"context_record",
			"task_type",
			"checklist_items",
		):
			self.assertTrue(meta.has_field(fieldname), f"Task missing field {fieldname}")

	def test_project_and_customer_custom_fields_exist(self):
		self.assertTrue(frappe.get_meta("Project").has_field("delivery_stage"))
		self.assertTrue(frappe.get_meta("Project").has_field("project_owner"))
		self.assertTrue(frappe.get_meta("Customer").has_field("short_name"))

	def test_task_cycle_status_defaults_to_created(self):
		project = frappe.get_doc(
			doctype="Project", project_name="Custom Field Test Project"
		).insert()
		task = frappe.get_doc(
			doctype="Task", subject="Custom Field Test Task", project=project.name
		).insert()
		self.assertEqual(task.cycle_status, "Created")
