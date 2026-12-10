import frappe
from frappe import _
from frappe.model.document import Document


class OBWorkNature(Document):
	def validate(self):
		self.nature = (self.nature or "").strip()
		if not self.nature:
			frappe.throw(_("Give the nature of work a name."))
