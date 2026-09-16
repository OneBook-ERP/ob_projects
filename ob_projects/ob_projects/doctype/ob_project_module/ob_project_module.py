import frappe
from frappe import _
from frappe.model.document import Document


class OBProjectModule(Document):
	def validate(self):
		self.module_name = (self.module_name or "").strip()
		if not self.module_name:
			frappe.throw(_("Give the module a name."))
