import frappe
from frappe.tests import IntegrationTestCase

from ob_projects.api.project_docs import get_project_docs
from ob_projects.api.project_pages import delete_page, get_page, get_pages, move_page, save_page


class TestProjectPages(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		self.suffix = frappe.generate_hash(length=6)
		self.project = frappe.get_doc(doctype="Project", project_name=f"Pages Project {self.suffix}").insert().name

	def _page(self, title, parent=None, project=None):
		return save_page(project or self.project, title, content=f"<p>{title}</p>", parent_page=parent)["name"]

	def _tree(self):
		return [(row["title"], row["parent_page"]) for row in get_pages(self.project)]

	def test_pages_nest_and_keep_the_order_they_were_made_in(self):
		setup = self._page("Setup")
		self._page("Decisions")
		self._page("Server access", parent=setup)
		self._page("GST settings", parent=setup)

		self.assertEqual(
			self._tree(),
			[("Setup", None), ("Server access", setup), ("Decisions", None), ("GST settings", setup)],
		)
		self.assertEqual(
			[row["title"] for row in get_pages(self.project) if row["parent_page"] == setup], ["Server access", "GST settings"]
		)

	def test_a_page_records_who_last_changed_it(self):
		name = self._page("Contacts")

		page = save_page(self.project, "Contacts", content="<p>Ravi — accounts</p>", name=name)

		self.assertEqual(page["content"], "<p>Ravi — accounts</p>")
		self.assertEqual(page["last_edited"]["user"], "Administrator")

	def test_renaming_leaves_the_content_alone(self):
		name = self._page("Notes")

		page = save_page(self.project, "Kickoff notes", name=name)

		self.assertEqual((page["title"], page["content"]), ("Kickoff notes", "<p>Notes</p>"))

	def test_a_page_moves_under_another_and_before_a_sibling(self):
		first, second = self._page("First"), self._page("Second")
		folder = self._page("Folder")

		move_page(second, parent_page=folder)
		move_page(first, parent_page=folder, before=second)

		under = [row["name"] for row in get_pages(self.project) if row["parent_page"] == folder]
		self.assertEqual(under, [first, second])

	def test_a_page_cannot_sit_under_itself_or_its_own_sub_page(self):
		top = self._page("Top")
		child = self._page("Child", parent=top)

		self.assertRaises(frappe.ValidationError, move_page, top, parent_page=child)
		self.assertRaises(frappe.ValidationError, move_page, top, parent_page=top)

	def test_a_page_cannot_sit_under_another_projects_page(self):
		other = frappe.get_doc(doctype="Project", project_name=f"Other {self.suffix}").insert().name
		elsewhere = self._page("Elsewhere", project=other)

		self.assertRaises(frappe.ValidationError, self._page, "Stray", parent=elsewhere)

	def test_a_page_with_pages_under_it_is_not_deleted(self):
		top = self._page("Top")
		child = self._page("Child", parent=top)

		self.assertRaises(frappe.ValidationError, delete_page, top)
		delete_page(child)
		delete_page(top)
		self.assertEqual(get_pages(self.project), [])

	def test_a_pages_files_show_with_it_and_in_the_projects_docs(self):
		name = self._page("Runbook")
		frappe.get_doc(
			doctype="File",
			file_name=f"runbook-{self.suffix}.txt",
			content=b"steps",
			attached_to_doctype="OB Project Page",
			attached_to_name=name,
			is_private=1,
		).insert()

		self.assertEqual([row["file_name"] for row in get_page(name)["files"]], [f"runbook-{self.suffix}.txt"])
		doc = next(row for row in get_project_docs(self.project)["files"] if row["file_name"] == f"runbook-{self.suffix}.txt")
		self.assertEqual((doc["source"], doc["source_label"]), ("page", "Runbook"))
