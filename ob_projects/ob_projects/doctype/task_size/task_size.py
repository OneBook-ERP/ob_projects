import frappe
from frappe import _
from frappe.model.document import Document


class TaskSize(Document):
	def validate(self):
		if (self.minutes or 0) <= 0:
			frappe.throw(_("Minutes must be more than zero."))
