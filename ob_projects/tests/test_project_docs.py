import frappe
from frappe.tests import IntegrationTestCase

from ob_projects.api.lifecycle import apply_transition
from ob_projects.api.project_docs import get_project_docs, set_doc_category
from ob_projects.api.tasks import quick_add_task


class TestProjectDocs(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		self.suffix = frappe.generate_hash(length=6)
		self.project = frappe.get_doc(doctype="Project", project_name=f"Docs Project {self.suffix}").insert().name
		self.task = quick_add_task("Ledger import", self.project, assignee="Administrator")["name"]

	def tearDown(self):
		frappe.set_user("Administrator")

	def _attach(self, doctype, name, file_name):
		return frappe.get_doc(
			doctype="File",
			file_name=file_name,
			content=b"document",
			attached_to_doctype=doctype,
			attached_to_name=name,
			is_private=1,
		).insert().name

	def _docs(self):
		return {row["file_name"]: row for row in get_project_docs(self.project)["files"]}

	def test_files_on_the_project_and_its_tasks_show_together_saying_where_they_live(self):
		self._attach("Project", self.project, f"sow-{self.suffix}.txt")
		self._attach("Task", self.task, f"spec-{self.suffix}.txt")
		other = frappe.get_doc(doctype="Project", project_name=f"Other {self.suffix}").insert().name
		self._attach("Project", other, f"elsewhere-{self.suffix}.txt")

		docs = self._docs()

		self.assertEqual(set(docs), {f"sow-{self.suffix}.txt", f"spec-{self.suffix}.txt"})
		self.assertEqual(docs[f"sow-{self.suffix}.txt"]["source"], "project")
		spec = docs[f"spec-{self.suffix}.txt"]
		self.assertEqual((spec["source"], spec["task"], spec["source_label"]), ("task", self.task, "Ledger import"))

	def test_a_send_backs_screenshots_show_under_their_task(self):
		task = frappe.get_doc("Task", self.task)
		apply_transition(task, "In Progress")
		log = frappe.get_all("Task Cycle Log", filters={"task": self.task}, pluck="name")[0]
		self._attach("Task Cycle Log", log, f"wrong-totals-{self.suffix}.txt")

		shot = self._docs()[f"wrong-totals-{self.suffix}.txt"]

		self.assertEqual((shot["source"], shot["task"]), ("send_back", self.task))

	def test_voice_notes_are_marked_so_they_can_be_kept_out_of_the_way(self):
		self._attach("Task", self.task, f"voice-note-{self.suffix}.webm")

		self.assertTrue(self._docs()[f"voice-note-{self.suffix}.webm"]["is_voice_note"])

	def test_a_file_is_filed_under_a_category(self):
		name = self._attach("Project", self.project, f"signoff-{self.suffix}.txt")

		set_doc_category(self.project, name, "Sign-off")

		self.assertEqual(self._docs()[f"signoff-{self.suffix}.txt"]["ob_doc_category"], "Sign-off")
		self.assertRaises(frappe.ValidationError, set_doc_category, self.project, name, "Gossip")

	def test_only_this_projects_files_can_be_filed_from_it(self):
		other = frappe.get_doc(doctype="Project", project_name=f"Other {self.suffix}").insert().name
		stranger = self._attach("Project", other, f"stranger-{self.suffix}.txt")

		self.assertRaises(frappe.PermissionError, set_doc_category, self.project, stranger, "Spec")
