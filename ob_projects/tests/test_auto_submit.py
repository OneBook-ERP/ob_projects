import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, get_datetime, getdate, today

from ob_projects.api.auto_submit import previous_working_day, run_auto_submit
from ob_projects.api.blocks import create_block
from ob_projects.api.settings import get_workspace_settings, save_timesheet_settings
from ob_projects.api.streaks import day_records
from ob_projects.api.timesheets import submit_day
from ob_projects.setup_defaults import ensure_task_types, ensure_timesheet_defaults
from ob_projects.tests.test_streaks import _company


class TestAutoSubmit(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		ensure_task_types()
		ensure_timesheet_defaults()

	def setUp(self):
		frappe.set_user("Administrator")
		self.suffix = frappe.generate_hash(length=6)
		self.user = self._member("late")
		self.day = previous_working_day(today())
		self._settings(enabled=1, at="12:00:00")

	def tearDown(self):
		frappe.set_user("Administrator")

	def _member(self, prefix):
		email = f"auto-{prefix}-{self.suffix}@example.com"
		user = frappe.get_doc(
			doctype="User", email=email, first_name=prefix.title(), send_welcome_email=0
		).insert(ignore_permissions=True)
		user.add_roles("Projects User")
		if not frappe.db.exists("Gender", "Other"):
			frappe.get_doc(doctype="Gender", gender="Other").insert(ignore_permissions=True)
		frappe.get_doc(
			doctype="Employee",
			first_name=prefix.title(),
			gender="Other",
			date_of_birth="1990-01-01",
			date_of_joining="2024-01-01",
			company=_company(),
			status="Active",
			user_id=email,
			create_user_permission=0,
		).insert(ignore_permissions=True)
		return email

	def _settings(self, enabled, at, last=None):
		frappe.db.set_single_value(
			"OB Projects Settings",
			{"auto_submit_timesheets": enabled, "auto_submit_time": at, "last_auto_submit_on": last},
		)
		frappe.clear_document_cache("OB Projects Settings", "OB Projects Settings")

	def _book(self, user=None, day=None):
		frappe.set_user(user or self.user)
		create_block(f"{day or self.day} 10:00:00", f"{day or self.day} 12:30:00", title="Client call")
		frappe.set_user("Administrator")

	def _sheet(self, user=None):
		return frappe.db.get_value(
			"Timesheet",
			{"user": user or self.user, "start_date": self.day, "docstatus": 1},
			["name", "ob_auto_submitted", "total_hours"],
			as_dict=True,
		)

	def _at(self, clock):
		return get_datetime(f"{today()} {clock}")

	def test_a_day_left_unsubmitted_goes_in_at_the_set_time_and_its_owner_is_told(self):
		self._book()

		run_auto_submit(now=self._at("12:05:00"))

		sheet = self._sheet()
		self.assertTrue(sheet.ob_auto_submitted)
		self.assertEqual(sheet.total_hours, 2.5)
		self.assertTrue(
			frappe.db.exists("Notification Log", {"for_user": self.user, "subject": ["like", "%submitted for you%"]})
		)

	def test_nothing_goes_in_before_the_set_time_or_when_switched_off(self):
		self._book()

		run_auto_submit(now=self._at("11:55:00"))
		self.assertIsNone(self._sheet())

		self._settings(enabled=0, at="12:00:00")
		run_auto_submit(now=self._at("12:05:00"))
		self.assertIsNone(self._sheet())

	def test_it_runs_once_a_day(self):
		self._settings(enabled=1, at="12:00:00", last=today())
		self._book()

		run_auto_submit(now=self._at("12:05:00"))

		self.assertIsNone(self._sheet())

	def test_a_day_already_submitted_or_with_nothing_booked_is_left_alone(self):
		submitted = self._member("ontime")
		self._book(user=submitted)
		frappe.set_user(submitted)
		submit_day(str(self.day))
		frappe.set_user("Administrator")

		run_auto_submit(now=self._at("12:05:00"))

		self.assertFalse(self._sheet(submitted).ob_auto_submitted)
		self.assertIsNone(self._sheet())

	def test_a_day_submitted_for_someone_does_not_keep_their_streak(self):
		self._book()

		run_auto_submit(now=self._at("12:05:00"))

		record = next(row for row in day_records([self.user], count=3)[self.user] if row["date"] == str(self.day))
		self.assertFalse(record["submitted"])
		self.assertFalse(record["kept"])

	def test_the_previous_working_day_skips_the_day_off(self):
		monday = getdate("2026-11-30")
		sunday = getdate("2026-11-29")

		# Six working days by default: Monday and Sunday both look back to Saturday.
		self.assertEqual(previous_working_day(monday), getdate("2026-11-28"))
		self.assertEqual(previous_working_day(sunday), getdate("2026-11-28"))
		self.assertEqual(previous_working_day(add_days(monday, 1)), monday)

	def test_a_manager_switches_it_on_and_sets_the_time(self):
		current = get_workspace_settings()

		saved = save_timesheet_settings(
			default_activity_type=current["default_activity_type"],
			activity_type_map=frappe.as_json(current["activity_type_map"]),
			auto_submit_timesheets="true",
			auto_submit_time="11:30",
		)

		self.assertEqual((saved["auto_submit_timesheets"], saved["auto_submit_time"]), (True, "11:30"))
