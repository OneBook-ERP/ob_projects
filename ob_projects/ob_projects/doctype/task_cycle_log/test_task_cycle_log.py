import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import random_string

# Skip auto-generation of test records for Task and User since they have complex test suites
IGNORE_TEST_RECORD_DEPENDENCIES = ["Task", "User"]


class TestTaskCycleLog(IntegrationTestCase):
	def test_create_cycle_log_entry(self):
		# Get a test company using global default or fallback to _Test Company
		company = frappe.defaults.get_global_default("company") or "_Test Company"

		# Use unique names to avoid conflicts with previous test runs
		unique_suffix = random_string(6)
		project_name = f"TCL Test Project {unique_suffix}"
		task_subject = f"TCL Test Task {unique_suffix}"

		project = frappe.get_doc(
			doctype="Project", project_name=project_name, company=company
		).insert()
		task = frappe.get_doc(
			doctype="Task", subject=task_subject, project=project.name
		).insert()

		log = frappe.get_doc(
			doctype="Task Cycle Log",
			task=task.name,
			to_status="Assigned",
			actor=frappe.session.user,
			actor_role="Team Member",
		).insert()

		self.assertTrue(log.name.startswith("TCL-"))
		self.assertEqual(log.task, task.name)
		self.assertEqual(log.to_status, "Assigned")
