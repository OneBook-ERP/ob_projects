import frappe
from frappe import _
from frappe.model.document import Document


class OBProjectPage(Document):
	"""One page of a project's knowledge: setup notes, decisions, contacts. Pages
	nest — a page with pages under it is what a folder would be elsewhere."""

	def validate(self):
		self.title = (self.title or "").strip()
		if self.parent_page:
			self._sits_inside_its_own_project()
			self._is_not_under_itself()
		if not self.flags.moving and (self.is_new() or self.has_value_changed("content") or self.has_value_changed("title")):
			self.last_edited_by = frappe.session.user

	def on_trash(self):
		if frappe.db.exists("OB Project Page", {"parent_page": self.name}):
			frappe.throw(_("Move or delete the pages under {0} first.").format(frappe.bold(self.title)))

	def _sits_inside_its_own_project(self):
		if frappe.db.get_value("OB Project Page", self.parent_page, "project") != self.project:
			frappe.throw(_("A page can only sit under a page of the same project."))

	def _is_not_under_itself(self):
		seen, page = set(), self.parent_page
		while page:
			if page == self.name or page in seen:
				frappe.throw(_("A page cannot sit under itself or one of its own sub-pages."))
			seen.add(page)
			page = frappe.db.get_value("OB Project Page", page, "parent_page")
