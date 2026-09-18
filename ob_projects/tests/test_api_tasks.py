import frappe
from frappe.tests import IntegrationTestCase

from ob_projects.api.tasks import (
	add_comment,
	assign_task,
	get_task_detail,
	quick_add_task,
	set_checklist,
	toggle_checklist_item,
	update_task,
)


class TestTaskAPIs(IntegrationTestCase):
	def _make_project(self, project_owner=None):
		customer = frappe.get_doc(
			doctype="Customer",
			customer_name=f"Task API Customer {frappe.generate_hash(length=6)}",
			customer_type="Company",
		).insert()
		return frappe.get_doc(
			doctype="Project",
			project_name=f"Task API Project {frappe.generate_hash(length=6)}",
			customer=customer.name,
			project_owner=project_owner,
		).insert()

	def _make_user(self, email, user_type="System User"):
		if frappe.db.exists("User", email):
			return frappe.get_doc("User", email)
		return frappe.get_doc(
			doctype="User", email=email, first_name="Task API", user_type=user_type, send_welcome_email=0
		).insert(ignore_permissions=True)

	def test_quick_add_creates_task_with_checklist(self):
		project = self._make_project()

		card = quick_add_task("Build GST report", project.name, checklist=["Draft query", " ", "Add filters"])

		self.assertEqual(card["subject"], "Build GST report")
		self.assertEqual(card["cycle_status"], "Created")
		self.assertEqual(card["checklist_total"], 2)
		self.assertEqual(card["checklist_done"], 0)
		self.assertEqual(card["project_name"], project.project_name)

	def test_quick_add_with_assignee_creates_todo_and_moves_to_assigned(self):
		project = self._make_project()

		card = quick_add_task("Assigned on create", project.name, assignee=frappe.session.user)

		self.assertEqual(card["cycle_status"], "Assigned")
		self.assertEqual([person["user"] for person in card["assignees"]], [frappe.session.user])
		self.assertTrue(
			frappe.db.exists(
				"ToDo",
				{"reference_type": "Task", "reference_name": card["name"], "allocated_to": frappe.session.user, "status": "Open"},
			)
		)
		logs = frappe.get_all("Task Cycle Log", filters={"task": card["name"]}, fields=["from_status", "to_status"])
		self.assertEqual([(log.from_status, log.to_status) for log in logs], [("Created", "Assigned")])

	def test_quick_add_requires_subject_and_project(self):
		project = self._make_project()
		self.assertRaises(frappe.ValidationError, quick_add_task, "  ", project.name)
		self.assertRaises(frappe.ValidationError, quick_add_task, "No project", None)

	def test_reassign_replaces_previous_assignee(self):
		project = self._make_project()
		other = self._make_user("task-api-other@example.com")
		card = quick_add_task("Reassign me", project.name, assignee=frappe.session.user)

		card = assign_task(card["name"], other.name)

		self.assertEqual([person["user"] for person in card["assignees"]], [other.name])
		self.assertEqual(card["cycle_status"], "Assigned")

	def test_update_task_rejects_status_fields(self):
		project = self._make_project()
		card = quick_add_task("Protected status", project.name)

		self.assertRaises(frappe.ValidationError, update_task, card["name"], {"cycle_status": "Closed"})
		self.assertRaises(frappe.ValidationError, update_task, card["name"], {"bounce_count": 0})

	def test_update_task_edits_allowed_fields(self):
		project = self._make_project()
		card = quick_add_task("Editable", project.name)

		card = update_task(card["name"], {"subject": "Edited", "task_type": "Report", "priority": "High"})

		self.assertEqual(card["subject"], "Edited")
		self.assertEqual(card["task_type"], "Report")
		self.assertEqual(card["priority"], "High")
		# When a task is scheduled is a matter for its blocks, not this endpoint.
		self.assertRaises(
			frappe.ValidationError, update_task, card["name"], {"planned_start": "2026-09-20 10:00:00"}
		)

	def test_checklist_round_trip(self):
		project = self._make_project()
		card = quick_add_task("Checklist", project.name)

		rows = set_checklist(card["name"], [{"label": "One"}, {"label": "Two", "is_complete": 1}])
		self.assertEqual([(row["label"], row["is_complete"]) for row in rows], [("One", 0), ("Two", 1)])

		rows = toggle_checklist_item(card["name"], rows[0]["name"], True)
		self.assertEqual([row["is_complete"] for row in rows], [1, 1])

	def test_detail_includes_log_comments_and_owner_transitions(self):
		project = self._make_project(project_owner=frappe.session.user)
		card = quick_add_task("Detail", project.name, assignee=frappe.session.user)
		add_comment(card["name"], "<p>First pass done</p><script>alert(1)</script>")

		detail = get_task_detail(card["name"])

		self.assertEqual(detail["task"]["name"], card["name"])
		self.assertEqual(detail["cycle_log"][0]["to_status"], "Assigned")
		self.assertEqual(len(detail["comments"]), 1)
		self.assertNotIn("<script>", detail["comments"][0]["content"])
		self.assertEqual([action["to_status"] for action in detail["transitions"]], ["In Progress"])
		self.assertTrue(detail["can_edit"])

	def test_empty_comment_raises(self):
		project = self._make_project()
		card = quick_add_task("Empty comment", project.name)
		self.assertRaises(frappe.ValidationError, add_comment, card["name"], "<p> </p>")

	def test_client_user_reads_own_task_but_not_others(self):
		project = self._make_project()
		other_project = self._make_project()
		own = quick_add_task("Client visible", project.name)
		foreign = quick_add_task("Client hidden", other_project.name)

		email = "task-api-client@example.com"
		self._make_user(email, user_type="Website User")
		contact = frappe.get_doc(doctype="Contact", first_name="Client")
		contact.append("email_ids", {"email_id": email, "is_primary": 1})
		contact.append("links", {"link_doctype": "Customer", "link_name": project.customer})
		contact.insert(ignore_permissions=True)

		original_user = frappe.session.user
		try:
			frappe.set_user(email)
			detail = get_task_detail(own["name"])
			self.assertEqual(detail["transitions"], [])
			self.assertFalse(detail["can_edit"])
			self.assertEqual(detail["attachments"], [])
			self.assertRaises(frappe.PermissionError, get_task_detail, foreign["name"])
			self.assertRaises(frappe.PermissionError, quick_add_task, "Client create", project.name)
		finally:
			frappe.set_user(original_user)

	def test_non_internal_user_cannot_mutate(self):
		project = self._make_project()
		card = quick_add_task("Locked", project.name)
		outsider = self._make_user("task-api-outsider@example.com", user_type="Website User")

		original_user = frappe.session.user
		try:
			frappe.set_user(outsider.name)
			self.assertRaises(frappe.PermissionError, assign_task, card["name"], outsider.name)
			self.assertRaises(frappe.PermissionError, update_task, card["name"], {"subject": "x"})
			self.assertRaises(frappe.PermissionError, set_checklist, card["name"], [])
			self.assertRaises(frappe.PermissionError, add_comment, card["name"], "hi")
		finally:
			frappe.set_user(original_user)
