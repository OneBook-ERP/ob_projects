import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, today

from ob_projects.api.scheduling import unschedule_task
from ob_projects.api.tasks import assign_and_schedule, quick_add_task
from ob_projects.api.team import get_team_schedule


class TestTeamSchedule(IntegrationTestCase):
	def _member(self, name):
		email = f"team-{name.lower()}-{frappe.generate_hash(length=5)}@example.com"
		frappe.get_doc(doctype="User", email=email, first_name=name, send_welcome_email=0).insert(ignore_permissions=True)
		if not frappe.db.exists("Gender", "Other"):
			frappe.get_doc(doctype="Gender", gender="Other").insert(ignore_permissions=True)
		frappe.get_doc(
			doctype="Employee",
			first_name=name,
			gender="Other",
			date_of_birth="1990-01-01",
			date_of_joining="2024-01-01",
			company=frappe.get_all("Company", pluck="name", limit=1)[0],
			status="Active",
			user_id=email,
			create_user_permission=0,
		).insert(ignore_permissions=True)
		return email

	def _project(self):
		customer = frappe.get_doc(
			doctype="Customer", customer_name=f"Team Client {frappe.generate_hash(length=6)}", customer_type="Company"
		).insert()
		return frappe.get_doc(doctype="Project", project_name=f"Team Project {frappe.generate_hash(length=6)}", customer=customer.name).insert().name

	def _row(self, schedule, user):
		return next(row for row in schedule["people"] if row["user"] == user)

	def test_groups_timed_tasks_by_person_with_load_counts(self):
		member = self._member("Mira")
		project = self._project()
		slot = quick_add_task(
			"Timed", project, assignee=member,
			planned_start=f"{today()} 10:00:00", planned_end=f"{today()} 11:30:00",
		)
		quick_add_task("Unplanned overdue", project, assignee=member, exp_end_date=add_days(today(), -2))

		row = self._row(get_team_schedule(today()), member)

		self.assertEqual([task["name"] for task in row["tasks"]], [slot["name"]])
		self.assertEqual(row["open_count"], 2)
		self.assertEqual(row["unscheduled_count"], 1)
		self.assertEqual(row["overdue_count"], 1)

	def test_backlog_separates_unassigned_from_unscheduled(self):
		member = self._member("Noor")
		project = self._project()
		loose = quick_add_task("Nobody has this", project)
		waiting = quick_add_task("Assigned, no time", project, assignee=member)

		backlog = get_team_schedule(today(), project=project)["backlog"]

		self.assertEqual([task["name"] for task in backlog["unassigned"]], [loose["name"]])
		self.assertEqual([task["name"] for task in backlog["unscheduled"]], [waiting["name"]])

	def test_project_filter_limits_scheduled_tasks(self):
		member = self._member("Ravi")
		wanted, other = self._project(), self._project()
		keep = quick_add_task("Wanted", wanted, assignee=member, planned_start=f"{today()} 09:00:00", planned_end=f"{today()} 10:00:00")
		quick_add_task("Other", other, assignee=member, planned_start=f"{today()} 11:00:00", planned_end=f"{today()} 12:00:00")

		row = self._row(get_team_schedule(today(), project=wanted), member)

		self.assertEqual([task["name"] for task in row["tasks"]], [keep["name"]])

	def test_rejects_bad_ranges(self):
		self.assertRaises(frappe.ValidationError, get_team_schedule, today(), add_days(today(), -1))
		self.assertRaises(frappe.ValidationError, get_team_schedule, today(), add_days(today(), 20))

	def test_assign_and_schedule_moves_task_to_new_person_and_slot(self):
		first, second = self._member("Ana"), self._member("Ben")
		card = quick_add_task("Move me", self._project(), assignee=first)

		card = assign_and_schedule(card["name"], second, f"{today()} 14:00:00", f"{today()} 15:00:00")

		self.assertEqual([person["user"] for person in card["assignees"]], [second])
		self.assertEqual(str(card["planned_start"]), f"{today()} 14:00:00")
		self.assertEqual(str(card["planned_date"]), today())

	def test_keep_others_adds_the_person_instead_of_replacing_the_pair(self):
		first, second, third = self._member("Dina"), self._member("Eli"), self._member("Fay")
		card = quick_add_task("Shared work", self._project(), assignees=[first, second])

		card = assign_and_schedule(
			card["name"], third, f"{today()} 09:00:00", f"{today()} 10:00:00", keep_others=True
		)

		self.assertEqual(sorted(person["user"] for person in card["assignees"]), sorted([first, second, third]))

	def test_a_shared_task_scheduled_for_one_person_shows_in_both_rows(self):
		first, second = self._member("Gita"), self._member("Hari")
		project = self._project()
		card = quick_add_task("Pair task", project, assignees=[first, second])

		assign_and_schedule(card["name"], first, f"{today()} 11:00:00", f"{today()} 12:00:00", keep_others=True)

		schedule = get_team_schedule(today())
		for user in (first, second):
			self.assertEqual([task["name"] for task in self._row(schedule, user)["tasks"]], [card["name"]])

	def test_unscheduling_keeps_the_people_and_clears_the_slot(self):
		member = self._member("Ira")
		project = self._project()
		card = quick_add_task("Back to the backlog", project, assignee=member)
		assign_and_schedule(card["name"], member, f"{today()} 13:00:00", f"{today()} 14:00:00")

		unschedule_task(card["name"])

		schedule = get_team_schedule(today())
		row = self._row(schedule, member)
		self.assertEqual(row["tasks"], [])
		self.assertEqual(row["unscheduled_count"], 1)
		self.assertIn(card["name"], [task["name"] for task in schedule["backlog"]["unscheduled"]])

	def test_assign_and_schedule_rejects_end_before_start(self):
		member = self._member("Cy")
		card = quick_add_task("Bad slot", self._project())
		self.assertRaises(
			frappe.ValidationError, assign_and_schedule, card["name"], member, f"{today()} 15:00:00", f"{today()} 14:00:00"
		)

	def test_outsider_cannot_view_team(self):
		outsider = frappe.get_doc(
			doctype="User", email="team-outsider@example.com", first_name="Out", user_type="Website User", send_welcome_email=0
		).insert(ignore_permissions=True)
		original_user = frappe.session.user
		try:
			frappe.set_user(outsider.name)
			self.assertRaises(frappe.PermissionError, get_team_schedule, today())
		finally:
			frappe.set_user(original_user)
