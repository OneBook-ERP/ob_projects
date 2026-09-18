import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import get_datetime, getdate


class OBTimeEntry(Document):
	"""One sitting of work: a stretch of someone's day.

	A block may be a task being worked on — a task can have several, on one day
	or across days — or time that belongs to no task at all, like standup. Both
	draw on My Day and the Team timeline, and both become rows on the day's
	timesheet.
	"""

	def validate(self):
		start, end = get_datetime(self.from_time), get_datetime(self.to_time)
		if end <= start:
			frappe.throw(_("A block has to end after it starts."))
		self.entry_date = getdate(start)

		if self.task and not self.project:
			self.project = frappe.db.get_value("Task", self.task, "project")
		self.title = (self.title or "").strip()
		if not self.title:
			self.title = frappe.db.get_value("Task", self.task, "subject") if self.task else ""
		if not self.title:
			frappe.throw(_("Say what the time was for."))

	def before_save(self):
		if not self.timesheet:
			return
		if self.has_value_changed("from_time") or self.has_value_changed("to_time"):
			frappe.throw(_("This time is on a submitted timesheet. Change it in Desk."))

	def on_trash(self):
		if self.timesheet:
			frappe.throw(_("This time is on a submitted timesheet. Remove it in Desk."))
