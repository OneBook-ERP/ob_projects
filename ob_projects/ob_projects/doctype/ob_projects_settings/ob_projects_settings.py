import frappe
from frappe import _
from frappe.model.document import Document


class OBProjectsSettings(Document):
	def validate(self):
		start, end = self.workday_start_hour, self.workday_end_hour
		if not (0 <= start < end <= 24):
			frappe.throw(_("The working day must start before it ends, between 0 and 24."))
		if not (0 < (self.capacity_hours or 0) <= end - start):
			frappe.throw(_("Hours of work must be more than zero and fit inside the working day."))
