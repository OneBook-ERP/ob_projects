import frappe
from frappe import _
from frappe.model.document import Document


class OBStreakMilestone(Document):
	"""A run of kept days worth something. What the perk is, is the company's
	business — the app only counts the days and says who has reached it."""

	def validate(self):
		self.title = (self.title or "").strip()
		if self.days < 1:
			frappe.throw(_("A milestone needs at least one day."))
