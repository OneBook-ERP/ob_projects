import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt


class OBWeekPlan(Document):
	"""What one person committed to for one week, frozen when it was made, so the
	review compares the week against the plan rather than against today."""

	def validate(self):
		from ob_projects.api.week_plans import week_start

		self.week_start = week_start(self.week_start)
		self._one_per_week()
		self._clean_items()

	def _one_per_week(self):
		other = frappe.db.exists(
			"OB Week Plan", {"user": self.user, "week_start": self.week_start, "name": ["!=", self.name]}
		)
		if other:
			frappe.throw(_("{0} already has a plan for this week.").format(self.user))

	def _clean_items(self):
		seen = set()
		for row in list(self.items):
			if row.task in seen:
				self.remove(row)
				continue
			seen.add(row.task)
			row.planned_hours = max(flt(row.planned_hours), 0)
