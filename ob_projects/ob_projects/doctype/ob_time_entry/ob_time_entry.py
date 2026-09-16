import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import get_datetime, getdate


class OBTimeEntry(Document):
	"""Time that isn't a task: standup, admin, an interview. It shows on My Day
	like any other block and goes into the day's timesheet as a task-less row."""

	def validate(self):
		self.title = (self.title or "").strip()
		if not self.title:
			frappe.throw(_("Say what the time was for."))
		start, end = get_datetime(self.from_time), get_datetime(self.to_time)
		if end <= start:
			frappe.throw(_("The end of a time entry has to be after its start."))
		self.entry_date = getdate(start)

	def before_save(self):
		if self.timesheet and self.has_value_changed("from_time"):
			frappe.throw(_("This time is already on a submitted timesheet. Change it in Desk."))
