import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import now_datetime


class OBProjectBlocker(Document):
	"""Something holding a project up that the work itself does not show: a
	decision, an access, a third party. Raised by hand, resolved by hand."""

	def validate(self):
		self.title = (self.title or "").strip()
		if self.is_new():
			self.raised_by = self.raised_by or frappe.session.user
		if self.task and frappe.db.get_value("Task", self.task, "project") != self.project:
			frappe.throw(_("Task {0} is not on project {1}.").format(self.task, self.project))
		self._stamp_resolution()

	def _stamp_resolution(self):
		if self.status == "Resolved" and not self.resolved_on:
			self.resolved_on = now_datetime()
			self.resolved_by = frappe.session.user
		elif self.status == "Open":
			self.resolved_on = self.resolved_by = None
