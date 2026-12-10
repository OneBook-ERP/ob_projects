from io import BytesIO

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import getdate
from openpyxl import Workbook, load_workbook

from ob_projects.api import task_sheet
from ob_projects.api.tasks import quick_add_task
from ob_projects.setup_defaults import ensure_task_sizes, ensure_task_types, ensure_work_natures
from ob_projects.tests.test_task_extras import _member


def _sheet(rows):
	book = Workbook()
	for row in rows:
		book.active.append(row)
	output = BytesIO()
	book.save(output)
	return output.getvalue()


class TestTaskSheet(IntegrationTestCase):
	"""A project's tasks go out to Excel and come back in as new tasks."""

	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		ensure_task_types()
		ensure_task_sizes()
		ensure_work_natures()

	def setUp(self):
		frappe.set_user("Administrator")
		self.builder = _member("sheet")
		self.project = frappe.get_doc(doctype="Project", project_name=f"Sheet {frappe.generate_hash(length=6)}").insert().name

	def tearDown(self):
		frappe.set_user("Administrator")

	def _upload(self, rows):
		return frappe.get_doc(
			doctype="File", file_name=f"tasks-{frappe.generate_hash(length=6)}.xlsx", content=_sheet(rows), is_private=1
		).insert().file_url

	def test_a_sheet_becomes_tasks_and_the_same_sheet_twice_makes_no_doubles(self):
		if not frappe.db.exists("Task Size", "M"):
			frappe.get_doc(doctype="Task Size", size="M", minutes=60).insert(ignore_permissions=True)
		rows = [
			["Subject", "Nature", "Size", "Assignees", "Due Date", "Checklist", "Description"],
			["Set up the GST template", "configuration", "M", self.builder, "2031-03-03", "Rates\nAccounts", "Two lines\nof notes"],
			["Map the bank feed", "Integration", None, None, None, None, None],
			["Map the bank feed", None, None, None, None, None, None],
			["", "Integration", None, None, None, None, None],
			["Wire the portal", "Gardening", None, "nobody@example.com", "someday", None, None],
		]

		preview = task_sheet.preview_import(self.project, self._upload(rows))["rows"]
		self.assertEqual([row["state"] for row in preview], ["ready", "ready", "skipped", "invalid", "invalid"])
		self.assertEqual(len(preview[4]["errors"]), 3)
		self.assertEqual(preview[2]["note"], "Repeats an earlier row")

		result = task_sheet.import_tasks(self.project, self._upload(rows))
		self.assertEqual((len(result["created"]), result["skipped"], result["invalid"]), (2, 1, 2))
		gst = frappe.get_doc("Task", {"project": self.project, "subject": "Set up the GST template"})
		self.assertEqual((gst.ob_work_nature, gst.task_size, str(getdate(gst.exp_end_date))), ("Configuration", "M", "2031-03-03"))
		self.assertEqual([item.label for item in gst.checklist_items], ["Rates", "Accounts"])
		self.assertEqual(gst.cycle_status, "Assigned")
		self.assertEqual(frappe.db.get_value("ToDo", {"reference_name": gst.name, "status": "Open"}, "allocated_to"), self.builder)

		again = task_sheet.import_tasks(self.project, self._upload(rows))
		self.assertEqual((again["created"], again["skipped"]), ([], 3))

	def test_a_sheet_without_a_subject_column_is_refused(self):
		self.assertRaises(frappe.ValidationError, task_sheet.preview_import, self.project, self._upload([["Task", "Size"], ["x", "M"]]))

	def test_someone_elses_upload_cannot_be_read(self):
		file_url = self._upload([["Subject"], ["Private plans"]])
		frappe.set_user(self.builder)
		self.assertRaises(frappe.ValidationError, task_sheet.preview_import, self.project, file_url)

	def test_export_lists_the_boards_tasks_with_a_sheet_of_accepted_values(self):
		quick_add_task("Export me", self.project, ob_work_nature="Integration", assignees=[self.builder])
		task_sheet.export_tasks(self.project)

		book = load_workbook(BytesIO(frappe.response.filecontent))
		tasks = list(book["Tasks"].values)
		self.assertEqual(tasks[0][:3], ("ID", "Status", "Subject"))
		self.assertEqual((tasks[1][2], tasks[1][5], tasks[1][9]), ("Export me", "Integration", self.builder))
		self.assertIn("Integration", [row[1] for row in book["Lists"].values])
