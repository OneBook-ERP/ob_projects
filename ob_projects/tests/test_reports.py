import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, today

from ob_projects.api.blocks import create_block
from ob_projects.api.lifecycle import apply_transition
from ob_projects.api.projects import create_project
from ob_projects.api.reports import get_delivery_report, get_people_report, get_task_report
from ob_projects.api.tasks import quick_add_task
from ob_projects.api.timesheets import submit_day


def _company():
	if not frappe.db.exists("Company", "_Test Company"):
		frappe.get_doc(
			doctype="Company", company_name="_Test Company", abbr="TC", default_currency="USD"
		).insert(ignore_permissions=True)
	return "_Test Company"


class TestReports(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		self.suffix = frappe.generate_hash(length=6)
		self.worker = self._member()
		self.customer = frappe.get_doc(
			doctype="Customer", customer_name=f"Report Client {self.suffix}", customer_type="Company"
		).insert().name
		self.project = create_project(
			f"Report Project {self.suffix}", self.customer, project_owner="Administrator", estimated_hours=10
		)["name"]

	def tearDown(self):
		frappe.set_user("Administrator")

	def _member(self):
		email = f"report-{self.suffix}@example.com"
		user = frappe.get_doc(
			doctype="User", email=email, first_name="Report Worker", send_welcome_email=0
		).insert(ignore_permissions=True)
		user.add_roles("Projects User")
		if not frappe.db.exists("Gender", "Other"):
			frappe.get_doc(doctype="Gender", gender="Other").insert(ignore_permissions=True)
		frappe.get_doc(
			doctype="Employee",
			first_name="Report Worker",
			gender="Other",
			date_of_birth="1990-01-01",
			date_of_joining="2024-01-01",
			company=_company(),
			status="Active",
			user_id=email,
			create_user_permission=0,
		).insert(ignore_permissions=True)
		return email

	def _logged_task(self, subject, size, hours, days_ago=1):
		"""A task of a given size, worked for `hours` on one day and submitted."""
		card = quick_add_task(subject, self.project, assignee=self.worker, task_size=size)
		day = add_days(today(), -days_ago)
		frappe.set_user(self.worker)
		create_block(f"{day} 09:00:00", f"{day} {9 + hours:02d}:00:00", task=card["name"])
		submit_day(day)
		frappe.set_user("Administrator")
		return card

	def _row(self, rows, name):
		return next(row for row in rows if row["name"] == name)

	def test_delivery_reads_planned_against_delivered(self):
		card = self._logged_task("Sized small, took long", "S", 4)
		task = frappe.get_doc("Task", card["name"])
		for status in ("In Progress", "Submitted for Review", "UAT Queued", "Client Approved", "Closed"):
			apply_transition(task, status, actor_role="Client" if status == "Client Approved" else "Project Owner")
			task.reload()

		row = self._row(get_delivery_report(), self.project)

		self.assertEqual(row["estimated_hours"], 10)
		self.assertEqual(row["logged_hours"], 4)
		self.assertEqual(row["variance_hours"], -6)
		self.assertEqual(row["tasks_done"], 1)
		self.assertEqual(row["done_pct"], 100)
		self.assertEqual(row["verdict"], "delivered")
		self.assertIsNotNone(row["review_hours"])

	def test_delivery_calls_out_a_project_past_its_estimate(self):
		self._logged_task("Over the budget", "S", 12)

		row = self._row(get_delivery_report(), self.project)

		self.assertEqual(row["logged_hours"], 12)
		self.assertEqual(row["variance_hours"], 2)
		self.assertEqual(row["verdict"], "over_budget")

	def test_people_read_hours_against_capacity(self):
		self._logged_task("A day's work", "M", 4)

		report = get_people_report(start=add_days(today(), -2), end=today())
		row = next(person for person in report["people"] if person["user"] == self.worker)

		self.assertEqual(row["logged_hours"], 4)
		self.assertEqual(row["days_worked"], 1)
		self.assertEqual(row["days_submitted"], 1)
		self.assertEqual(row["days_unsubmitted"], 0)
		self.assertEqual(row["capacity_hours"], report["working_days"] * report["capacity_per_day"])
		self.assertGreater(row["utilisation"], 0)

	def test_people_show_days_worked_but_not_submitted(self):
		card = quick_add_task("Booked, not submitted", self.project, assignee=self.worker)
		frappe.set_user(self.worker)
		create_block(f"{today()} 09:00:00", f"{today()} 11:00:00", task=card["name"])
		frappe.set_user("Administrator")

		report = get_people_report(start=today(), end=today())
		row = next(person for person in report["people"] if person["user"] == self.worker)

		self.assertEqual(row["booked_hours"], 2)
		self.assertEqual(row["logged_hours"], 0)
		self.assertEqual(row["days_unsubmitted"], 1)

	def test_tasks_flag_an_abnormal_run(self):
		over = self._logged_task("Half an hour that took four", "S", 4)
		fine = self._logged_task("About right", "L", 2, days_ago=2)

		rows = get_task_report(start=add_days(today(), -3), end=today(), project=self.project)

		over_row = self._row(rows, over["name"])
		self.assertEqual(over_row["expected_hours"], 0.5)
		self.assertEqual(over_row["logged_hours"], 4)
		self.assertEqual(over_row["ratio"], 8)
		self.assertIn("over_run", over_row["flags"])
		# Sorted worst first, so the run-away task leads.
		self.assertEqual(rows[0]["name"], over["name"])
		self.assertNotIn("over_run", self._row(rows, fine["name"])["flags"])

	def test_tasks_can_be_filtered_to_one_flag(self):
		self._logged_task("Run away", "S", 4)
		self._logged_task("Sensible", "L", 2, days_ago=2)

		rows = get_task_report(start=add_days(today(), -3), end=today(), project=self.project, flag="over_run")

		self.assertEqual([row["subject"] for row in rows], ["Run away"])

	def test_reports_are_for_system_managers(self):
		frappe.set_user(self.worker)
		try:
			for report in (get_delivery_report, get_people_report, get_task_report):
				self.assertRaises(frappe.PermissionError, report)
		finally:
			frappe.set_user("Administrator")
