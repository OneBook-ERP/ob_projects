import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, now_datetime, today

from ob_projects.api.blocks import create_block
from ob_projects.api.lifecycle import apply_transition
from ob_projects.api.project_overview import get_project_overview, save_blocker, set_blocker_status
from ob_projects.api.tasks import quick_add_task
from ob_projects.tests.test_teams import _company


class TestProjectOverview(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		self.suffix = frappe.generate_hash(length=6)
		self.builder = self._user("builder", "Projects User")
		self.customer = frappe.get_doc(
			doctype="Customer", customer_name=f"Overview Client {self.suffix}", customer_type="Company"
		).insert().name
		self.project = frappe.get_doc(
			doctype="Project",
			project_name=f"Overview Project {self.suffix}",
			customer=self.customer,
			project_owner="Administrator",
			estimated_hours=10,
			contract_value=100000,
		).insert().name

	def tearDown(self):
		frappe.set_user("Administrator")

	def _user(self, prefix, role):
		email = f"overview-{prefix}-{self.suffix}@example.com"
		user = frappe.get_doc(
			doctype="User", email=email, first_name=prefix.title(), send_welcome_email=0
		).insert(ignore_permissions=True)
		user.add_roles(role)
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

	def _task(self, subject):
		return quick_add_task(subject, self.project, assignee=self.builder)["name"]

	def _blockers(self, overview):
		return {row["name"]: row["reasons"] for row in overview["blockers"]}

	def test_status_counts_deliverables_and_how_much_is_done(self):
		self._task("Chart of accounts")
		done = frappe.get_doc("Task", self._task("Opening balances"))
		frappe.db.set_value("Task", done.name, "cycle_status", "Closed")

		status = get_project_overview(self.project)["status"]

		self.assertEqual((status["total"], status["done"], status["open"]), (2, 1, 1))
		self.assertEqual(status["done_pct"], 50.0)

	def test_late_and_sent_back_work_shows_as_a_blocker_without_anyone_typing_it(self):
		late = self._task("Late import")
		frappe.db.set_value("Task", late, "exp_end_date", add_days(today(), -2))
		bounced = self._task("Bounced report")
		frappe.db.set_value("Task", bounced, "bounce_count", 2)
		self._task("Fine work")

		blockers = self._blockers(get_project_overview(self.project))

		self.assertEqual(set(blockers), {late, bounced})
		self.assertIn("overdue", blockers[late])
		self.assertIn("bounced", blockers[bounced])

	def test_a_review_left_for_days_blocks_the_project(self):
		name = self._task("Unreviewed work")
		task = frappe.get_doc("Task", name)
		apply_transition(task, "In Progress")
		task.reload()
		apply_transition(task, "Submitted for Review")
		frappe.db.set_value(
			"Task Cycle Log", {"task": name, "to_status": "Submitted for Review"}, "timestamp", add_days(now_datetime(), -3)
		)

		self.assertIn("review_waiting", self._blockers(get_project_overview(self.project))[name])

	def test_uat_waiting_on_the_client_for_days_blocks_the_project(self):
		name = self._task("GST report")
		task = frappe.get_doc("Task", name)
		for status in ("In Progress", "Submitted for Review", "UAT Queued"):
			apply_transition(task, status, actor_role="Project Owner")
			task.reload()
		queued = frappe.get_all("Client UAT Queue", filters={"task": name}, pluck="name")
		frappe.db.set_value("Client UAT Queue", queued[0], "creation", add_days(now_datetime(), -4))

		blocker = next(row for row in get_project_overview(self.project)["blockers"] if row["name"] == name)

		self.assertIn("uat_waiting", blocker["reasons"])
		self.assertEqual(blocker["uat_waiting_days"], 4)

	def test_a_blocker_raised_by_hand_stays_open_until_resolved(self):
		frappe.set_user(self.builder)
		rows = save_blocker(self.project, "Waiting for client's GST login", waiting_on="Client", assigned_to=self.builder)
		blocker = rows[0]
		self.assertEqual((blocker["status"], blocker["raised_by"]), ("Open", self.builder))

		resolved = set_blocker_status(blocker["name"], "Resolved")[0]
		self.assertEqual((resolved["status"], resolved["resolved_by"]), ("Resolved", self.builder))
		self.assertTrue(resolved["resolved_on"])

		reopened = set_blocker_status(blocker["name"], "Open")[0]
		self.assertIsNone(reopened["resolved_on"])

	def test_a_blocker_cannot_point_at_another_projects_task(self):
		other = frappe.get_doc(doctype="Project", project_name=f"Other {self.suffix}").insert().name
		stranger = quick_add_task("Elsewhere", other)["name"]

		self.assertRaises(frappe.ValidationError, save_blocker, self.project, "Wrong task", task=stranger)

	def test_hours_are_counted_against_the_estimate_and_by_week(self):
		task = self._task("Ledger import")
		frappe.set_user(self.builder)
		create_block(f"{today()} 10:00:00", f"{today()} 12:30:00", task=task)
		frappe.set_user("Administrator")

		overview = get_project_overview(self.project)
		timing = overview["timing"]

		self.assertEqual(timing["logged_hours"], 2.5)
		self.assertEqual(timing["used_pct"], 25.0)
		self.assertEqual(timing["weeks"][-1]["hours"], 2.5)
		person = next(row for row in overview["people"] if row["user"] == self.builder)
		self.assertEqual((person["hours"], person["open_tasks"]), (2.5, 1))

	def test_money_is_shown_to_system_managers_only(self):
		self.assertTrue(get_project_overview(self.project)["show_money"])
		self.assertEqual(get_project_overview(self.project)["money"]["contract_value"], 100000)

		frappe.set_user(self.builder)
		overview = get_project_overview(self.project)
		self.assertFalse(overview["show_money"])
		self.assertNotIn("money", overview)

	def test_recent_moves_show_who_moved_what(self):
		name = self._task("Payroll export")
		apply_transition(frappe.get_doc("Task", name), "In Progress")

		activity = get_project_overview(self.project)["activity"]

		self.assertEqual((activity[0]["task"], activity[0]["to_status"]), (name, "In Progress"))
