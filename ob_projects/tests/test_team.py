import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, today

from ob_projects.api.blocks import create_block, delete_block, move_block
from ob_projects.api.tasks import quick_add_task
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

	def test_groups_blocks_by_person_with_load_counts(self):
		member = self._member("Mira")
		project = self._project()
		timed = quick_add_task(
			"Timed", project, assignee=member,
			planned_start=f"{today()} 10:00:00", planned_end=f"{today()} 11:30:00",
		)
		quick_add_task("Unplanned overdue", project, assignee=member, exp_end_date=add_days(today(), -2))

		row = self._row(get_team_schedule(today()), member)

		self.assertEqual([block["task"] for block in row["blocks"]], [timed["name"]])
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

	def test_project_filter_limits_blocks(self):
		member = self._member("Ravi")
		wanted, other = self._project(), self._project()
		keep = quick_add_task("Wanted", wanted, assignee=member, planned_start=f"{today()} 09:00:00", planned_end=f"{today()} 10:00:00")
		quick_add_task("Other", other, assignee=member, planned_start=f"{today()} 11:00:00", planned_end=f"{today()} 12:00:00")

		row = self._row(get_team_schedule(today(), project=wanted), member)

		self.assertEqual([block["task"] for block in row["blocks"]], [keep["name"]])

	def test_rejects_bad_ranges(self):
		self.assertRaises(frappe.ValidationError, get_team_schedule, today(), add_days(today(), -1))
		self.assertRaises(frappe.ValidationError, get_team_schedule, today(), add_days(today(), 20))

	def test_scheduling_work_for_someone_puts_them_on_the_task(self):
		first, second = self._member("Ana"), self._member("Ben")
		card = quick_add_task("Share me", self._project(), assignee=first)

		create_block(f"{today()} 14:00:00", f"{today()} 15:00:00", task=card["name"], user=second)

		schedule = get_team_schedule(today())
		self.assertEqual([block["task"] for block in self._row(schedule, second)["blocks"]], [card["name"]])
		# The person already on it keeps their place; the task is simply shared.
		self.assertTrue(
			frappe.db.exists("ToDo", {"reference_name": card["name"], "allocated_to": first, "status": "Open"})
		)

	def test_a_task_can_have_a_sitting_for_each_person(self):
		first, second = self._member("Gita"), self._member("Hari")
		card = quick_add_task("Pair task", self._project(), assignees=[first, second])

		create_block(f"{today()} 09:00:00", f"{today()} 10:00:00", task=card["name"], user=first)
		create_block(f"{today()} 14:00:00", f"{today()} 15:00:00", task=card["name"], user=second)

		schedule = get_team_schedule(today())
		self.assertEqual([block["from_time"].strftime("%H:%M") for block in self._row(schedule, first)["blocks"]], ["09:00"])
		self.assertEqual([block["from_time"].strftime("%H:%M") for block in self._row(schedule, second)["blocks"]], ["14:00"])

	def test_shared_work_waits_in_the_backlog_until_everyone_has_a_sitting(self):
		first, second = self._member("Lena"), self._member("Milo")
		card = quick_add_task("Shared job", self._project(), assignees=[first, second])

		create_block(f"{today()} 09:00:00", f"{today()} 10:00:00", task=card["name"], user=first)

		schedule = get_team_schedule(today())
		# One sitting booked, one still to place: the task stays findable.
		self.assertIn(card["name"], [task["name"] for task in schedule["backlog"]["unscheduled"]])
		self.assertEqual(self._row(schedule, first)["unscheduled_count"], 0)
		self.assertEqual(self._row(schedule, second)["unscheduled_count"], 1)

		create_block(f"{today()} 14:00:00", f"{today()} 15:00:00", task=card["name"], user=second)

		schedule = get_team_schedule(today())
		self.assertNotIn(card["name"], [task["name"] for task in schedule["backlog"]["unscheduled"]])
		self.assertEqual(self._row(schedule, second)["unscheduled_count"], 0)

	def test_a_task_can_be_split_into_two_sittings_in_a_day(self):
		member = self._member("Ivy")
		card = quick_add_task("Interrupted", self._project(), assignee=member)

		morning = create_block(f"{today()} 09:00:00", f"{today()} 10:00:00", task=card["name"], user=member)
		create_block(f"{today()} 14:00:00", f"{today()} 15:00:00", task=card["name"], user=member)

		row = self._row(get_team_schedule(today()), member)
		self.assertEqual([block["task"] for block in row["blocks"]], [card["name"], card["name"]])
		self.assertEqual(frappe.db.get_value("Task", card["name"], "planned_date").strftime("%Y-%m-%d"), today())

		delete_block(morning["name"])
		self.assertEqual(len(self._row(get_team_schedule(today()), member)["blocks"]), 1)

	def test_moving_a_block_to_another_person_hands_the_work_over(self):
		first, second = self._member("Jo"), self._member("Kim")
		card = quick_add_task("Hand over", self._project(), assignee=first)
		block = create_block(f"{today()} 09:00:00", f"{today()} 10:00:00", task=card["name"], user=first)

		move_block(block["name"], f"{today()} 11:00:00", f"{today()} 12:00:00", user=second)

		schedule = get_team_schedule(today())
		self.assertEqual(self._row(schedule, first)["blocks"], [])
		self.assertEqual([block["task"] for block in self._row(schedule, second)["blocks"]], [card["name"]])

	def test_taking_a_block_off_the_timeline_keeps_the_people(self):
		member = self._member("Ira")
		card = quick_add_task("Back to the backlog", self._project(), assignee=member)
		block = create_block(f"{today()} 13:00:00", f"{today()} 14:00:00", task=card["name"], user=member)

		delete_block(block["name"])

		schedule = get_team_schedule(today())
		row = self._row(schedule, member)
		self.assertEqual(row["blocks"], [])
		self.assertEqual(row["unscheduled_count"], 1)
		self.assertIn(card["name"], [task["name"] for task in schedule["backlog"]["unscheduled"]])
		self.assertIsNone(frappe.db.get_value("Task", card["name"], "planned_date"))

	def test_a_block_rejects_an_end_before_its_start(self):
		member = self._member("Cy")
		card = quick_add_task("Bad slot", self._project())
		self.assertRaises(
			frappe.ValidationError, create_block, f"{today()} 15:00:00", f"{today()} 14:00:00", task=card["name"], user=member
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
