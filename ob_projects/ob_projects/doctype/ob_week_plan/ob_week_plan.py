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
		self._clean_goals()
		self._clean_items()

	def _one_per_week(self):
		other = frappe.db.exists(
			"OB Week Plan", {"user": self.user, "week_start": self.week_start, "name": ["!=", self.name]}
		)
		if other:
			frappe.throw(_("{0} already has a plan for this week.").format(self.user))

	def _clean_goals(self):
		keys = set()
		for row in list(self.goals):
			row.title = (row.title or "").strip()
			if not row.title:
				self.remove(row)
				continue
			if not row.key or row.key in keys:
				row.key = frappe.generate_hash(length=10)
			keys.add(row.key)
			row.planned_hours = max(flt(row.planned_hours), 0)

	def _clean_items(self):
		keys = {row.key for row in self.goals}
		seen = set()
		for row in list(self.items):
			if row.task in seen:
				self.remove(row)
				continue
			seen.add(row.task)
			row.planned_hours = max(flt(row.planned_hours), 0)
			# A task whose goal was removed stays in the plan on its own.
			if row.goal and row.goal not in keys:
				row.goal = None
