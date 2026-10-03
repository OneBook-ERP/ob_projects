import frappe
from frappe.tests import IntegrationTestCase

from ob_projects.api.lifecycle import apply_transition
from ob_projects.api.tasks import get_task_detail, quick_add_task


class TestSendBackScreenshots(IntegrationTestCase):
	"""A send-back carries the picture of what was wrong, not only the words."""

	def setUp(self):
		frappe.set_user("Administrator")
		self.suffix = frappe.generate_hash(length=6)
		customer = frappe.get_doc(
			doctype="Customer", customer_name=f"Shot Client {self.suffix}", customer_type="Company"
		).insert()
		self.project = (
			frappe.get_doc(
				doctype="Project", project_name=f"Shot Project {self.suffix}", customer=customer.name
			)
			.insert()
			.name
		)
		self.builder = frappe.get_doc(
			doctype="User", email=f"shot-builder-{self.suffix}@example.com", first_name="Builder", send_welcome_email=0
		).insert(ignore_permissions=True).name
		self.task = quick_add_task("Build the report", self.project, assignee=self.builder)
		self.doc = frappe.get_doc("Task", self.task["name"])
		for status in ("In Progress", "Submitted for Review"):
			apply_transition(self.doc, status)
			self.doc.reload()

	def _loose_file(self, name="deviation.png", owner=None):
		"""A file uploaded with nothing to attach it to, as the dialog does."""
		file = frappe.get_doc(
			doctype="File",
			file_name=f"{self.suffix}-{name}",
			content="a tiny picture",
			is_private=1,
		).insert(ignore_permissions=True)
		if owner:
			frappe.db.set_value("File", file.name, "owner", owner, update_modified=False)
		return file.name

	def test_the_screenshots_land_on_the_send_back(self):
		shot = self._loose_file()

		apply_transition(self.doc, "Owner Rejected", reason="Totals are wrong", attachments=[shot])

		self.assertEqual(
			frappe.db.get_value("File", shot, ["attached_to_doctype", "attached_to_name"], as_dict=True).attached_to_doctype,
			"Task Cycle Log",
		)
		log = frappe.db.get_value("File", shot, "attached_to_name")
		self.assertEqual(frappe.db.get_value("Task Cycle Log", log, "to_status"), "Owner Rejected")

	def test_the_assignee_reads_them_with_the_reason(self):
		shot = self._loose_file()
		apply_transition(self.doc, "Owner Rejected", reason="See the screenshot", attachments=[shot])

		detail = get_task_detail(self.task["name"])

		send_back = next(row for row in detail["cycle_log"] if row.to_status == "Owner Rejected")
		self.assertEqual(send_back.reason, "See the screenshot")
		self.assertEqual([file.name for file in send_back.attachments], [shot])
		# The row that puts the work back in progress carries no pictures of its own.
		back_to_work = next(row for row in detail["cycle_log"] if row.to_status == "In Progress")
		self.assertEqual(back_to_work.attachments, [])

	def test_someone_else_attachment_is_left_alone(self):
		other = frappe.get_doc(
			doctype="User", email=f"shot-{self.suffix}@example.com", first_name="Shot", send_welcome_email=0
		).insert(ignore_permissions=True)
		theirs = self._loose_file("not-mine.png", owner=other.name)

		apply_transition(self.doc, "Owner Rejected", reason="Nice try", attachments=[theirs])

		self.assertIsNone(frappe.db.get_value("File", theirs, "attached_to_name"))

	def test_a_file_already_attached_somewhere_does_not_move(self):
		attached = frappe.get_doc(
			doctype="File",
			file_name=f"{self.suffix}-already.png",
			content="a tiny picture",
			is_private=1,
			attached_to_doctype="Task",
			attached_to_name=self.task["name"],
		).insert(ignore_permissions=True)

		apply_transition(self.doc, "Owner Rejected", reason="Wrong file", attachments=[attached.name])

		self.assertEqual(frappe.db.get_value("File", attached.name, "attached_to_name"), self.task["name"])

	def test_a_send_back_still_needs_words(self):
		shot = self._loose_file()

		self.assertRaises(
			frappe.ValidationError, apply_transition, self.doc, "Owner Rejected", None, "Project Owner", [shot]
		)
