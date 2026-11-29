import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, today

from ob_projects.api.blocks import create_block
from ob_projects.api.lifecycle import apply_transition
from ob_projects.api.boards import get_standup_radar
from ob_projects.api.standup import get_team_standup
from ob_projects.api.tasks import quick_add_task
from ob_projects.api.teams import save_team
from ob_projects.tests.test_teams import _company


class TestTeamStandup(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		self.suffix = frappe.generate_hash(length=6)
		self.anna = self._member("anna")
		self.ravi = self._member("ravi")
		self.outsider = self._member("outsider")
		self.project = frappe.get_doc(
			doctype="Project", project_name=f"Standup Project {self.suffix}"
		).insert().name
		save_team(team_name=f"Standup Team {self.suffix}", members=frappe.as_json([self.anna, self.ravi]))
		self.team = f"Standup Team {self.suffix}"

	def tearDown(self):
		frappe.set_user("Administrator")

	def _member(self, prefix):
		email = f"standup-{prefix}-{self.suffix}@example.com"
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

	def _book(self, card, user, day):
		frappe.set_user(user)
		create_block(f"{day} 10:00:00", f"{day} 11:00:00", task=card["name"])
		frappe.set_user("Administrator")

	def _board(self):
		return {row.name: row.reasons for row in get_team_standup(team=self.team)}

	def test_the_board_holds_everyone_on_the_team(self):
		annas = quick_add_task("Anna's today", self.project, assignee=self.anna)
		ravis = quick_add_task("Ravi's slipped", self.project, assignee=self.ravi)
		theirs = quick_add_task("Outsider's today", self.project, assignee=self.outsider)
		self._book(annas, self.anna, today())
		apply_transition(frappe.get_doc("Task", ravis["name"]), "In Progress")
		self._book(ravis, self.ravi, add_days(today(), -2))
		self._book(theirs, self.outsider, today())

		board = self._board()

		self.assertEqual(board[annas["name"]], ["planned"])
		self.assertEqual(board[ravis["name"]], ["slipped"])
		self.assertNotIn(theirs["name"], board)

	def test_a_shared_task_appears_once_with_every_reason(self):
		shared = quick_add_task("Shared work", self.project, assignee=self.anna)
		frappe.get_doc(
			doctype="ToDo", allocated_to=self.ravi, reference_type="Task", reference_name=shared["name"], description="Shared"
		).insert(ignore_permissions=True)
		apply_transition(frappe.get_doc("Task", shared["name"]), "In Progress")
		self._book(shared, self.anna, today())
		self._book(shared, self.ravi, add_days(today(), -2))

		standup = get_team_standup(team=self.team)

		self.assertEqual([row.name for row in standup].count(shared["name"]), 1)
		# Anna has it today, but Ravi has not touched it since his sitting: his
		# slip is still worth a word, and outranks a plain "today".
		self.assertEqual(self._board()[shared["name"]], ["slipped"])

	def test_work_waiting_on_review_has_not_slipped(self):
		card = quick_add_task("Handed in", self.project, assignee=self.anna)
		task = frappe.get_doc("Task", card["name"])
		apply_transition(task, "In Progress")
		self._book(card, self.anna, add_days(today(), -2))
		task.reload()
		apply_transition(task, "Submitted for Review")

		self.assertEqual(self._board().get(card["name"]), ["waiting"])

	def test_a_projects_manager_runs_anyones_standup(self):
		card = quick_add_task("Anna's today", self.project, assignee=self.anna)
		self._book(card, self.anna, today())
		manager = self._member("lead")
		frappe.get_doc("User", manager).add_roles("Projects Manager")

		frappe.set_user(self.ravi)
		self.assertRaises(frappe.PermissionError, get_standup_radar, user=self.anna)

		frappe.set_user(manager)
		self.assertEqual([row.name for row in get_standup_radar(user=self.anna)], [card["name"]])

	def test_work_nobody_has_planned_is_on_the_board_as_not_planned(self):
		quiet = quick_add_task("Never booked", self.project, assignee=self.anna)
		late = quick_add_task("Never booked and late", self.project, assignee=self.anna)
		frappe.db.set_value("Task", late["name"], "exp_end_date", add_days(today(), -2))

		board = self._board()

		self.assertEqual(board[quiet["name"]], ["unplanned"])
		self.assertEqual(board[late["name"]], ["overdue", "unplanned"])

	def test_work_booked_for_a_later_day_is_planned_and_stays_off_until_then(self):
		later = quick_add_task("Booked for Friday", self.project, assignee=self.anna)
		self._book(later, self.anna, add_days(today(), 2))

		self.assertNotIn(later["name"], self._board())

	def test_unbooked_work_waiting_on_review_is_waiting_not_unplanned(self):
		card = quick_add_task("Done, never booked", self.project, assignee=self.anna)
		task = frappe.get_doc("Task", card["name"])
		apply_transition(task, "In Progress")
		task.reload()
		apply_transition(task, "Submitted for Review")

		self.assertEqual(self._board()[card["name"]], ["waiting"])

	def test_the_board_counts_every_open_task_my_tasks_does(self):
		from ob_projects.api.boards import DONE_STATUSES, get_resource_board

		for subject in ("One", "Two", "Three"):
			quick_add_task(subject, self.project, assignee=self.ravi)
		self._book(quick_add_task("Today", self.project, assignee=self.ravi), self.ravi, today())

		open_tasks = {card.name for card in get_resource_board(user=self.ravi) if card.cycle_status not in DONE_STATUSES}
		self.assertTrue(open_tasks)
		self.assertLessEqual(open_tasks, set(self._board()))
