import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, add_to_date, now_datetime, today

from ob_projects.api.blocks import create_block
from ob_projects.api.dashboard import get_manager_dashboard
from ob_projects.api.lifecycle import apply_transition
from ob_projects.api.tasks import quick_add_task
from ob_projects.api.teams import save_team
from ob_projects.tests.test_teams import _company


class TestManagerDashboard(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		self.suffix = frappe.generate_hash(length=6)
		self.builder = self._user("builder", "Projects User")
		self.manager = self._user("manager", "Projects Manager")
		self.customer = frappe.get_doc(
			doctype="Customer", customer_name=f"Dash Client {self.suffix}", customer_type="Company"
		).insert().name
		self.project = frappe.get_doc(
			doctype="Project",
			project_name=f"Dash Project {self.suffix}",
			customer=self.customer,
			project_owner="Administrator",
			estimated_hours=10,
		).insert().name
		save_team(team_name=f"Dash Team {self.suffix}", members=frappe.as_json([self.builder]))
		self.team = f"Dash Team {self.suffix}"

	def tearDown(self):
		frappe.set_user("Administrator")

	def _user(self, prefix, role):
		email = f"dash-{prefix}-{self.suffix}@example.com"
		user = frappe.get_doc(
			doctype="User", email=email, first_name=prefix.title(), send_welcome_email=0
		).insert(ignore_permissions=True)
		user.add_roles(role)
		if not frappe.db.exists("Gender", "Other"):
			frappe.get_doc(doctype="Gender", gender="Other").insert(ignore_permissions=True)
		# Only employees count as the team; anyone else is treated as a client.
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

	def _client(self, dashboard):
		return next(row for row in dashboard["clients"] if row["customer"] == self.customer)

	def _person(self, dashboard):
		return next(row for row in dashboard["people"] if row["user"] == self.builder)

	def _to_client(self, subject):
		card = quick_add_task(subject, self.project, assignee=self.builder)
		task = frappe.get_doc("Task", card["name"])
		for status in ("In Progress", "Submitted for Review", "UAT Queued"):
			apply_transition(task, status, actor_role="Project Owner")
			task.reload()
		return task

	def test_only_managers_see_the_dashboard(self):
		frappe.set_user(self.builder)
		self.assertRaises(frappe.PermissionError, get_manager_dashboard)

		frappe.set_user(self.manager)
		self.assertTrue(any(team["name"] == self.team for team in get_manager_dashboard()["teams"]))

	def test_money_is_shown_to_system_managers_only(self):
		frappe.set_user(self.manager)
		dashboard = get_manager_dashboard()
		self.assertFalse(dashboard["show_money"])
		self.assertNotIn("money", self._client(dashboard))

		frappe.set_user("Administrator")
		dashboard = get_manager_dashboard()
		self.assertTrue(dashboard["show_money"])
		self.assertIn("contract_value", self._client(dashboard)["money"])

	# Away from midnight, so "half an hour ago" is still today.
	@IntegrationTestCase.freeze_time("2026-11-25 11:00:00")
	def test_a_person_today_shows_what_they_are_on_and_what_they_have_booked(self):
		card = quick_add_task("Ledger import", self.project, assignee=self.builder)
		start = add_to_date(now_datetime(), minutes=-30)
		frappe.set_user(self.builder)
		create_block(str(start), str(add_to_date(start, hours=1)), task=card["name"])
		frappe.set_user("Administrator")

		person = self._person(get_manager_dashboard())

		self.assertEqual(person["now_on"]["subject"], "Ledger import")
		self.assertEqual(person["booked_today"], 1.0)
		self.assertEqual(person["open_tasks"], 1)
		self.assertIn(self.team, person["teams"])

	def test_work_untouched_since_an_earlier_day_is_stuck_as_slipped(self):
		card = quick_add_task("Bank reconciliation", self.project, assignee=self.builder)
		task = frappe.get_doc("Task", card["name"])
		apply_transition(task, "In Progress")
		earlier = add_days(today(), -3)
		frappe.set_user(self.builder)
		create_block(f"{earlier} 10:00:00", f"{earlier} 11:00:00", task=card["name"])
		frappe.set_user("Administrator")

		stuck = {row["name"]: row["reasons"] for row in get_manager_dashboard()["stuck"]}

		self.assertIn("slipped", stuck[card["name"]])

	def test_a_task_sent_back_twice_is_stuck(self):
		card = quick_add_task("Payroll export", self.project, assignee=self.builder)
		task = frappe.get_doc("Task", card["name"])
		apply_transition(task, "In Progress")
		for _round in range(2):
			task.reload()
			apply_transition(task, "Submitted for Review")
			task.reload()
			apply_transition(task, "Owner Rejected", reason="Totals wrong", actor_role="Project Owner")

		stuck = {row["name"]: row["reasons"] for row in get_manager_dashboard()["stuck"]}

		self.assertIn("bounced", stuck[card["name"]])

	def test_a_client_shows_what_waits_on_them_and_how_long(self):
		self._to_client("GST report")
		queued = frappe.get_all("Client UAT Queue", filters={"customer": self.customer}, pluck="name")
		frappe.db.set_value("Client UAT Queue", queued[0], "creation", add_days(now_datetime(), -4))

		client = self._client(get_manager_dashboard())

		self.assertEqual(client["uat_waiting"], 1)
		self.assertEqual(client["uat_oldest_days"], 4)
		self.assertEqual(client["with_client"], 1)

	def test_a_pending_uat_row_whose_task_moved_on_is_not_waiting_on_the_client(self):
		task = self._to_client("Sent back after UAT queued")
		frappe.db.set_value("Task", task.name, "cycle_status", "In Progress")

		self.assertEqual(self._client(get_manager_dashboard())["uat_waiting"], 0)

	def test_a_review_left_for_days_is_stuck_on_the_owner(self):
		card = quick_add_task("Unreviewed work", self.project, assignee=self.builder)
		task = frappe.get_doc("Task", card["name"])
		apply_transition(task, "In Progress")
		task.reload()
		apply_transition(task, "Submitted for Review")
		frappe.db.set_value(
			"Task Cycle Log",
			{"task": card["name"], "to_status": "Submitted for Review"},
			"timestamp",
			add_days(now_datetime(), -3),
		)

		stuck = {row["name"]: row["reasons"] for row in get_manager_dashboard()["stuck"]}

		self.assertIn("review_waiting", stuck[card["name"]])

	def test_a_client_rejection_counts_against_the_clients_approval_rate(self):
		for subject in ("Approved one", "Rejected one"):
			self._to_client(subject)
		decisions = {"Approved one": "Client Approved", "Rejected one": "Client Rejected"}
		for subject, to_status in decisions.items():
			task = frappe.get_doc("Task", {"subject": subject, "project": self.project})
			apply_transition(task, to_status, reason="Not what we asked" if "Rejected" in to_status else None, actor_role="Client")

		client = self._client(get_manager_dashboard())

		self.assertEqual(client["client_approved"], 1)
		self.assertEqual(client["client_rejected"], 1)
		self.assertEqual(client["rejection_pct"], 50.0)

	def test_overdue_work_puts_a_client_at_risk(self):
		card = quick_add_task("Late work", self.project, assignee=self.builder)
		frappe.db.set_value("Task", card["name"], "exp_end_date", add_days(today(), -2))

		client = self._client(get_manager_dashboard())

		self.assertEqual(client["overdue"], 1)
		self.assertEqual(client["health"], "at_risk")

	def test_a_client_with_nothing_wrong_is_on_track(self):
		quick_add_task("Fresh work", self.project, assignee=self.builder)

		self.assertEqual(self._client(get_manager_dashboard())["health"], "on_track")
