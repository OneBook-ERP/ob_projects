import json

import frappe
from frappe import _
from frappe.model.document import Document


class OBSavedView(Document):
	def validate(self):
		self.view_label = (self.view_label or "").strip()
		if not self.view_label:
			frappe.throw(_("Give the view a name."))
		if not (self.route or "").startswith("/"):
			frappe.throw(_("A view needs the page it opens."))
		try:
			json.loads(self.view_state or "{}")
		except ValueError:
			frappe.throw(_("The view's saved filters are unreadable."))
