import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, getdate, today

from ob_projects.api.blocks import create_block
from ob_projects.api.lifecycle import apply_transition
from ob_projects.api.tasks import quick_add_task
from ob_projects.api.teams import save_team
from ob_projects.api.week_plans import (
	carry_over,
	get_team_week,
	get_week,
	mark_goal,
	save_week_plan,
	save_week_review,
	week_end,
	week_start,
)
from ob_projects.tests.test_teams import _company


class TestWeekPlans(IntegrationTestCase):
	def setUp(self):
		# Mid-week, mid-morning: work booked and finished "today" must fall inside
		# the Monday-to-Saturday week, whatever day the suite happens to run.
		self.clock = self.freeze_time("2026-11-25 11:00:00")
		self.clock.__enter__()
		frappe.set_user("Administrator")
		self.suffix = frappe.generate_hash(length=6)
		self.meera = self._member("meera")
		self.karan = self._member("karan")
		self.manager = self._member("manager", role="Projects Manager")
		self.project = frappe.get_doc(
			doctype="Project", project_name=f"Week Project {self.suffix}", engagement="Internal"
		).insert().name
		self.week = week_start(today())

	def tearDown(self):
		frappe.set_user("Administrator")
		self.clock.__exit__(None, None, None)

	def _member(self, prefix, role="Projects User"):
		email = f"week-{prefix}-{self.suffix}@example.com"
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

	def _task(self, subject, user=None):
		return quick_add_task(subject, self.project, assignee=user or self.meera)["name"]

	def _book(self, task, hours, user=None):
		user = user or self.meera
		frappe.set_user(user)
		create_block(f"{today()} 09:00:00", f"{today()} {9 + hours:02d}:00:00", task=task)
		frappe.set_user("Administrator")

	def _plan(self, *items, user=None):
		user = user or self.meera
		frappe.set_user(user)
		week = save_week_plan(user=user, week=str(self.week), items=frappe.as_json([{"task": t, "planned_hours": h} for t, h in items]))
		frappe.set_user("Administrator")
		return week

	def test_a_week_runs_from_monday_to_the_last_working_day(self):
		start = week_start(today())

		self.assertEqual(start.weekday(), 0)
		# Six working days by default: Monday to Saturday.
		self.assertEqual(week_end(start), getdate(add_days(start, 5)))

	def test_a_plan_holds_each_task_once_and_freezes_the_weeks_capacity(self):
		task = self._task("Ledger import")

		week = self._plan((task, 3), (task, 5))

		self.assertEqual([(item["name"], item["planned_hours"]) for item in week["items"]], [(task, 3)])
		self.assertEqual(week["plan"]["planned_by"], self.meera)
		self.assertGreater(week["capacity_hours"], 0)
		self.assertNotIn(task, [card["name"] for card in week["candidates"]])

	def test_people_plan_their_own_week_and_managers_plan_anyones(self):
		task = self._task("Karan's work", user=self.karan)

		frappe.set_user(self.meera)
		self.assertRaises(
			frappe.PermissionError,
			save_week_plan,
			user=self.karan,
			week=str(self.week),
			items=frappe.as_json([{"task": task, "planned_hours": 2}]),
		)

		frappe.set_user(self.manager)
		week = save_week_plan(user=self.karan, week=str(self.week), items=frappe.as_json([{"task": task, "planned_hours": 2}]))
		self.assertEqual(week["plan"]["planned_by"], self.manager)

	def test_the_review_sets_the_week_against_its_plan(self):
		finished = self._task("Finished this week")
		open_task = self._task("Still going")
		unplanned = self._task("Came up midweek")
		self._plan((finished, 4), (open_task, 6))
		self._book(finished, 3)
		self._book(open_task, 2)
		self._book(unplanned, 1)
		for status in ("In Progress", "Closed"):
			apply_transition(frappe.get_doc("Task", finished), status)

		frappe.set_user(self.meera)
		review = get_week(week=str(self.week))["review"]

		by_task = {row["name"]: row for row in review["items"]}
		self.assertTrue(by_task[finished]["done"])
		self.assertEqual(by_task[finished]["booked_hours"], 3)
		self.assertFalse(by_task[open_task]["done"])
		self.assertEqual([row["name"] for row in review["unplanned"]], [unplanned])
		self.assertEqual(
			{key: review["totals"][key] for key in ("committed", "completed", "planned_hours", "booked_planned_hours", "booked_unplanned_hours")},
			{"committed": 2, "completed": 1, "planned_hours": 10, "booked_planned_hours": 5, "booked_unplanned_hours": 1},
		)

	def test_unfinished_work_carries_into_next_week(self):
		finished = self._task("Done and dusted")
		open_task = self._task("Spills over")
		self._plan((finished, 2), (open_task, 6))
		self._book(open_task, 2)
		for status in ("In Progress", "Closed"):
			apply_transition(frappe.get_doc("Task", finished), status)

		frappe.set_user(self.meera)
		next_week = carry_over(week=str(self.week))

		self.assertEqual(getdate(next_week["week_start"]), getdate(add_days(self.week, 7)))
		self.assertEqual(
			[(item["name"], item["planned_hours"], item["carried_over"]) for item in next_week["items"]],
			[(open_task, 4, 1)],
		)

	def test_a_review_note_records_who_reviewed(self):
		task = self._task("Reviewed week")
		self._plan((task, 2))

		frappe.set_user(self.manager)
		week = save_week_review(user=self.meera, week=str(self.week), review_note="Good week")

		self.assertEqual(week["plan"]["review_note"], "Good week")
		self.assertEqual(week["plan"]["reviewed_by"], self.manager)

	def test_the_team_week_sums_each_persons_plan(self):
		save_team(team_name=f"Week Team {self.suffix}", members=frappe.as_json([self.meera, self.karan]))
		task = self._task("Team work")
		self._plan((task, 5))
		self._book(task, 2)

		frappe.set_user(self.manager)
		people = {row["user"]: row for row in get_team_week(team=f"Week Team {self.suffix}", week=str(self.week))["people"]}

		self.assertEqual((people[self.meera]["planned_hours"], people[self.meera]["booked_hours"]), (5, 2))
		self.assertFalse(people[self.karan]["has_plan"])

		frappe.set_user(self.meera)
		self.assertRaises(frappe.PermissionError, get_team_week, team=f"Week Team {self.suffix}", week=str(self.week))

	def _plan_goals(self, goals, items=(), user=None):
		user = user or self.meera
		frappe.set_user(user)
		week = save_week_plan(
			user=user,
			week=str(self.week),
			goals=frappe.as_json(goals),
			items=frappe.as_json([{"task": t, "planned_hours": h, "goal": g} for t, h, g in items]),
		)
		frappe.set_user("Administrator")
		return week

	def test_a_goal_needs_no_task_and_is_done_when_ticked(self):
		self._plan_goals([{"key": "calls", "title": "Call five leads", "planned_hours": 3}])

		frappe.set_user(self.meera)
		before = get_week(week=str(self.week))["review"]
		after = mark_goal(week=str(self.week), key="calls", done=1)["review"]

		self.assertEqual(before["goals"][0]["title"], "Call five leads")
		self.assertEqual((before["totals"]["committed"], before["totals"]["completed"]), (1, 0))
		self.assertEqual(before["totals"]["planned_hours"], 3)
		self.assertTrue(after["goals"][0]["done"])
		self.assertEqual(after["totals"]["completed"], 1)

	def test_a_goal_with_tasks_shows_progress_and_is_done_when_they_all_are(self):
		first, second = self._task("Close UAT one"), self._task("Close UAT two")
		week = self._plan_goals(
			[{"key": "uat", "title": "Close the UAT backlog"}],
			[(first, 2, "uat"), (second, 3, "uat")],
		)
		self.assertEqual([item["goal"] for item in week["items"]], ["uat", "uat"])
		for status in ("In Progress", "Closed"):
			apply_transition(frappe.get_doc("Task", first), status)

		frappe.set_user(self.meera)
		goal = get_week(week=str(self.week))["review"]["goals"][0]
		self.assertEqual((goal["tasks_done"], goal["tasks_total"], goal["done"]), (1, 2, False))

		frappe.set_user("Administrator")
		for status in ("In Progress", "Closed"):
			apply_transition(frappe.get_doc("Task", second), status)
		frappe.set_user(self.meera)
		self.assertTrue(get_week(week=str(self.week))["review"]["goals"][0]["done"])

	def test_a_task_whose_goal_is_gone_stays_on_its_own(self):
		task = self._task("Orphaned")

		week = self._plan_goals([], [(task, 2, "missing")])

		self.assertIsNone(week["items"][0]["goal"])
		self.assertEqual(week["review"]["totals"]["committed"], 1)

	def test_an_unfinished_goal_carries_over_with_only_its_unfinished_tasks(self):
		done, left = self._task("Done part"), self._task("Left part")
		self._plan_goals(
			[{"key": "uat", "title": "Close the UAT backlog"}, {"key": "demo", "title": "Prepare the demo", "planned_hours": 2, "done": 1}],
			[(done, 2, "uat"), (left, 4, "uat")],
		)
		for status in ("In Progress", "Closed"):
			apply_transition(frappe.get_doc("Task", done), status)

		frappe.set_user(self.meera)
		following = carry_over(week=str(self.week))

		self.assertEqual([(goal["title"], goal["carried_over"]) for goal in following["goals"]], [("Close the UAT backlog", 1)])
		key = following["goals"][0]["key"]
		self.assertEqual([(item["name"], item["goal"]) for item in following["items"]], [(left, key)])
