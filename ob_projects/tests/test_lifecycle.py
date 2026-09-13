import frappe
from frappe.tests import IntegrationTestCase

from ob_projects.api.lifecycle import transition_task


class TestTransitionTask(IntegrationTestCase):
	def _make_task(self, project_owner=None, **kwargs):
		project_name = f"Lifecycle Test Project {frappe.generate_hash(length=8)}"
		project = frappe.get_doc(
			doctype="Project", project_name=project_name, project_owner=project_owner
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
