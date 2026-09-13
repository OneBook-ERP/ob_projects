import frappe
from frappe.tests import IntegrationTestCase

from ob_projects.api.scheduling import schedule_task, reschedule_task


class TestScheduling(IntegrationTestCase):
	def _make_task(self):
		import uuid
		test_id = str(uuid.uuid4())[:8]
		project = frappe.get_doc(doctype="Project", project_name=f"Scheduling Test Project {test_id}").insert()
		return frappe.get_doc(doctype="Task", subject="Scheduling Test Task", project=project.name).insert()

	def test_schedule_task_sets_planned_fields(self):
		task = self._make_task()

		result = schedule_task(task.name, "2026-02-01 09:00:00", "2026-02-01 10:00:00")

		self.assertEqual(str(result["planned_date"]), "2026-02-01")
		task.reload()
		self.assertEqual(str(task.planned_date), "2026-02-01")

	def test_reschedule_task_updates_existing_schedule(self):
		task = self._make_task()
		schedule_task(task.name, "2026-02-01 09:00:00", "2026-02-01 10:00:00")

		reschedule_task(task.name, "2026-02-02 11:00:00", "2026-02-02 12:00:00")

		task.reload()
		self.assertEqual(str(task.planned_date), "2026-02-02")

	def test_raises_permission_error_without_task_write_permission(self):
		test_user = frappe.get_doc(
			doctype="User",
			email="scheduling-noperm@example.com",
			first_name="No Perm",
			send_welcome_email=0,
		).insert(ignore_permissions=True)

		task = self._make_task()
		original_user = frappe.session.user
		try:
			frappe.set_user(test_user.email)
			self.assertRaises(
				frappe.PermissionError, schedule_task, task.name, "2026-02-01 09:00:00", "2026-02-01 10:00:00"
			)
		finally:
			frappe.set_user(original_user)

	def test_schedule_task_raises_validation_error_on_invalid_datetime(self):
		task = self._make_task()
		self.assertRaises(
			frappe.ValidationError, schedule_task, task.name, "", "2026-02-01 10:00:00"
		)

	def test_schedule_task_raises_validation_error_on_empty_datetime(self):
		task = self._make_task()
		self.assertRaises(
			frappe.ValidationError, schedule_task, task.name, "0000-00-00 00:00:00", "2026-02-01 10:00:00"
		)

	def test_schedule_task_raises_validation_error_on_malformed_datetime(self):
		task = self._make_task()
		self.assertRaises(
			frappe.ValidationError, schedule_task, task.name, "not-a-date", "2026-02-01 10:00:00"
		)
