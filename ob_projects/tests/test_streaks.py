import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, today

from ob_projects.api.blocks import create_block
from ob_projects.api.lifecycle import _log_transition
from ob_projects.api.streaks import (
	day_records,
	get_streaks,
	run_of_kept_days,
	team_day_records,
	working_days_back,
)
from ob_projects.api.tasks import quick_add_task
from ob_projects.api.timesheets import submit_day
from ob_projects.setup_defaults import ensure_streak_milestones, ensure_task_types, ensure_timesheet_defaults


def _company():
	if not frappe.db.exists("Company", "_Test Company"):
		frappe.get_doc(
			doctype="Company", company_name="_Test Company", abbr="TC", default_currency="USD"
		).insert(ignore_permissions=True)
	return "_Test Company"


class TestStreaks(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		ensure_task_types()
		ensure_timesheet_defaults()
		ensure_streak_milestones()

	def setUp(self):
		frappe.set_user("Administrator")
		self.suffix = frappe.generate_hash(length=6)
		self.user = self._member("streak")
		customer = frappe.get_doc(
			doctype="Customer", customer_name=f"Streak Client {self.suffix}", customer_type="Company"
		).insert()
		self.project = (
			frappe.get_doc(doctype="Project", project_name=f"Streak Project {self.suffix}", customer=customer.name)
			.insert()
			.name
		)
		# The last few working days, so a test reads the same whatever day it runs on.
		self.days = working_days_back(today(), 5)
		frappe.set_user(self.user)

	def tearDown(self):
		frappe.set_user("Administrator")

	def _member(self, prefix):
		email = f"{prefix}-{self.suffix}@example.com"
		user = frappe.get_doc(
			doctype="User", email=email, first_name=f"Streak {prefix}", send_welcome_email=0
		).insert(ignore_permissions=True)
		user.add_roles("Projects User")
		if not frappe.db.exists("Gender", "Other"):
			frappe.get_doc(doctype="Gender", gender="Other").insert(ignore_permissions=True)
		frappe.get_doc(
			doctype="Employee",
			first_name=f"Streak {prefix}",
			gender="Other",
			date_of_birth="1990-01-01",
			date_of_joining="2024-01-01",
			company=_company(),
			status="Active",
			user_id=email,
			create_user_permission=0,
		).insert(ignore_permissions=True)
		return email

	def _keep(self, day, user=None):
		"""Book an hour on a day and submit it — a day kept."""
		if user:
			frappe.set_user(user)
		create_block(f"{day} 09:00:00", f"{day} 10:00:00", title="Work")
		submit_day(str(day))

	def _records(self, user=None):
		user = user or self.user
		return day_records([user], count=5)[user]

	def test_a_submitted_day_with_nothing_overdue_is_kept(self):
		for day in self.days[:-1]:
			self._keep(day)

		records = self._records()

		self.assertTrue(all(record["kept"] for record in records[:-1]))
		self.assertEqual(run_of_kept_days(records), 4)

	def test_a_day_nobody_submitted_breaks_the_run(self):
		for day in self.days[:-1]:
			if day == self.days[1]:
				continue
			self._keep(day)

		records = self._records()

		# Counted back from the last full day: the two days after the gap.
		self.assertEqual(run_of_kept_days(records), 2)
		self.assertFalse(records[1]["kept"])
		self.assertFalse(records[1]["submitted"])

	def test_a_task_past_its_date_costs_the_day(self):
		for day in self.days[:-1]:
			self._keep(day)
		quick_add_task(
			"Late work", self.project, assignee=self.user, exp_end_date=str(add_days(self.days[-2], -1))
		)

		records = self._records()

		self.assertEqual(records[-2]["overdue"], 1)
		self.assertFalse(records[-2]["kept"])
		self.assertTrue(records[-2]["submitted"])
		self.assertEqual(run_of_kept_days(records), 0)

	def test_a_late_task_stops_counting_once_the_client_approves_it(self):
		for day in self.days[:-1]:
			self._keep(day)
		card = quick_add_task(
			"Approved late", self.project, assignee=self.user, exp_end_date=str(add_days(self.days[0], -1))
		)
		frappe.set_user("Administrator")
		# Approved on the second day: late before it, finished from it on. The
		# owner never closed it, so no Closed row exists.
		frappe.db.set_value("Task", card["name"], "cycle_status", "Client Approved")
		_log_transition(card["name"], "Client Review", "Client Approved", "Client", None)
		frappe.db.set_value(
			"Task Cycle Log", {"task": card["name"], "to_status": "Client Approved"}, "timestamp", f"{self.days[1]} 12:00:00"
		)

		records = self._records()

		self.assertEqual(records[0]["overdue"], 1)
		self.assertEqual([record["overdue"] for record in records[1:]], [0, 0, 0, 0])

	def test_a_task_approved_before_the_window_never_counts_as_late(self):
		card = quick_add_task(
			"Approved long ago", self.project, assignee=self.user, exp_end_date=str(add_days(self.days[0], -30))
		)
		frappe.set_user("Administrator")
		frappe.db.set_value("Task", card["name"], "cycle_status", "Client Approved")
		_log_transition(card["name"], "Client Review", "Client Approved", "Client", None)
		frappe.db.set_value(
			"Task Cycle Log",
			{"task": card["name"], "to_status": "Client Approved"},
			"timestamp",
			f"{add_days(self.days[0], -20)} 12:00:00",
		)

		self.assertEqual([record["overdue"] for record in self._records()], [0, 0, 0, 0, 0])

	def test_today_is_reported_but_cannot_break_the_run(self):
		for day in self.days[:-1]:
			self._keep(day)

		streaks = get_streaks()

		self.assertEqual(streaks["current"], 4)
		self.assertFalse(streaks["today"]["submitted"])
		self.assertFalse(streaks["today"]["kept"])
		self.assertEqual(streaks["today"]["date"], str(self.days[-1]))

	def test_a_team_keeps_a_day_only_when_everyone_does(self):
		other = self._member("mate")
		frappe.set_user("Administrator")
		team = frappe.get_doc(
			doctype="OB Team",
			team_name=f"Streak Team {self.suffix}",
			members=[{"user": self.user}, {"user": other}],
		).insert(ignore_permissions=True)
		for day in self.days[:-1]:
			self._keep(day, user=self.user)
		self._keep(self.days[-2], user=other)
		frappe.set_user("Administrator")

		shared, people = team_day_records(team.name, count=5)

		self.assertEqual(run_of_kept_days(shared), 1)
		self.assertEqual(shared[-2]["missing"], [])
		self.assertIn(other, shared[1]["missing"])
		self.assertEqual(run_of_kept_days(people[self.user]), 4)
		self.assertEqual(run_of_kept_days(people[other]), 1)

	def test_the_next_milestone_says_how_many_days_are_left(self):
		for day in self.days[:-1]:
			self._keep(day)

		progress = get_streaks()["milestones"]

		self.assertEqual(progress["next"]["days"], 6)
		self.assertEqual(progress["to_go"], 2)
		self.assertEqual(progress["reached"], [])
