import frappe
import unittest


class TestTaskCycleLog(unittest.TestCase):
	def test_create_cycle_log_entry(self):
		# Find or create test project and task - use frappe.db methods to avoid complex validation
		project_name = "TCL Test Project"
		task_name = "TCL Test Task"

		# Check if project exists, if not, try to create it minimally
		if not frappe.db.exists("Project", project_name):
			# Get a company or create one
			company = frappe.db.get_value("Company")
			if not company:
				# Create a minimal company
				frappe.get_doc({
					"doctype": "Company",
					"company_name": "Test Company Ltd.",
					"country": "United States",
					"default_currency": "USD"
				}).db_insert()
				company = "Test Company Ltd."

			frappe.get_doc({
				"doctype": "Project",
				"name": project_name,
				"project_name": project_name,
				"company": company,
				"status": "Open"
			}).db_insert()

		project = frappe.get_doc("Project", project_name)

		# Check if task exists, if not create it
		if not frappe.db.exists("Task", task_name):
			frappe.get_doc({
				"doctype": "Task",
				"name": task_name,
				"subject": task_name,
				"project": project.name,
				"status": "Open"
			}).db_insert()

		task = frappe.get_doc("Task", task_name)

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
