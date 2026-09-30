import frappe
from frappe import _
from frappe.model.document import Document


class OBTeam(Document):
	"""A team and the people in it. What a team's work goes through is a matter
	for the project — a client project runs the full cycle, an internal one does
	not — so a team is simply who belongs to it."""

	def validate(self):
		self.team_name = (self.team_name or "").strip()
		if not self.team_name:
			frappe.throw(_("Give the team a name."))
		seen = set()
		for row in list(self.members):
			if row.user in seen:
				self.remove(row)
				continue
			seen.add(row.user)
