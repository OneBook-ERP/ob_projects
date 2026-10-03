import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, today

from ob_projects.api.blocks import create_block
from ob_projects.api.boards import get_resource_board, get_schedule
from ob_projects.api.lifecycle import allowed_transitions, apply_transition
from ob_projects.api.projects import create_project
from ob_projects.api.tasks import quick_add_task
from ob_projects.api.team import get_team_schedule
from ob_projects.api.teams import delete_team, get_team_overview, get_teams, my_teams, save_team


def _company():
	if not frappe.db.exists("Company", "_Test Company"):
		frappe.get_doc(
			doctype="Company", company_name="_Test Company", abbr="TC", default_currency="INR"
		).insert(ignore_permissions=True)
	return "_Test Company"


class TestTeams(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		self.suffix = frappe.generate_hash(length=6)
		self.seller = self._member("seller")
		self.builder = self._member("builder")
		self.customer = frappe.get_doc(
			doctype="Customer", customer_name=f"Team Client {self.suffix}", customer_type="Company"
		).insert().name

	def tearDown(self):
		frappe.set_user("Administrator")

	def _member(self, prefix):
		email = f"team-{prefix}-{self.suffix}@example.com"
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

	def _team(self, label, members):
		save_team(team_name=f"{label} {self.suffix}", members=frappe.as_json(members))
		return f"{label} {self.suffix}"

	def test_a_team_is_the_people_in_it(self):
		name = self._team("Sales", [self.seller])

		teams = get_teams()
		team = next(row for row in teams["teams"] if row["name"] == name)

		self.assertEqual([person["user"] for person in team["members"]], [self.seller])
		frappe.set_user(self.seller)
		self.assertEqual(my_teams(), [name])

	def test_someone_can_be_in_more_than_one_team(self):
		sales = self._team("Presales", [self.seller, self.builder])
		delivery = self._team("Delivery", [self.builder])

		frappe.set_user(self.builder)
		self.assertEqual(sorted(my_teams()), sorted([sales, delivery]))

	def test_a_board_shows_one_team_when_one_is_asked_for(self):
		sales = self._team("Sales board", [self.builder])
		delivery = self._team("Delivery board", [self.builder])
		project = create_project(f"Shared {self.suffix}", self.customer)["name"]
		sold = quick_add_task("Write the proposal", project, assignee=self.builder, ob_team=sales)
		built = quick_add_task("Build the report", project, assignee=self.builder, ob_team=delivery)

		frappe.set_user(self.builder)
		names = [row["name"] for row in get_resource_board(team=sales)]

		self.assertIn(sold["name"], names)
		self.assertNotIn(built["name"], names)
		# Asking for no team keeps everything in view.
		self.assertEqual(len(get_resource_board()), 2)

	def test_the_timeline_shows_only_that_team(self):
		sales = self._team("Sales people", [self.seller])
		project = create_project(f"Timeline {self.suffix}", self.customer)["name"]
		task = quick_add_task("Call the client", project, assignee=self.seller)
		create_block(f"{today()} 09:00:00", f"{today()} 10:00:00", task=task["name"], user=self.seller)

		schedule = get_team_schedule(today(), team=sales)

		self.assertEqual([person["user"] for person in schedule["people"]], [self.seller])

	def test_the_backlog_keeps_work_nobody_has_filed(self):
		sales = self._team("Sales backlog", [self.seller])
		filed = create_project(f"Filed {self.suffix}", self.customer, ob_team=sales)["name"]
		unfiled = create_project(f"Unfiled {self.suffix}", self.customer)["name"]
		theirs = quick_add_task("Write the proposal", filed)
		nobodys = quick_add_task("Someone should look at this", unfiled)

		backlog = get_team_schedule(today(), team=sales)["backlog"]["unassigned"]
		names = [card["name"] for card in backlog]

		# Hiding the unfiled pool loses it: it would be invisible from every team.
		self.assertIn(theirs["name"], names)
		self.assertIn(nobodys["name"], names)

	def test_a_project_joining_a_team_takes_its_tasks_with_it(self):
		sales = self._team("Sales later", [self.seller])
		project = create_project(f"Late {self.suffix}", self.customer)["name"]
		task = quick_add_task("Already in flight", project)
		moved = quick_add_task("Moved on purpose", project, ob_team=self._team("Elsewhere", [self.builder]))

		joined = frappe.get_doc("Project", project)
		joined.ob_team = sales
		joined.save(ignore_permissions=True)

		self.assertEqual(frappe.db.get_value("Task", task["name"], "ob_team"), sales)
		# A task somebody moved to another team on purpose stays there.
		self.assertNotEqual(frappe.db.get_value("Task", moved["name"], "ob_team"), sales)

	def test_the_overview_counts_a_team_own_work(self):
		sales = self._team("Sales cards", [self.seller])
		other = self._team("Delivery cards", [self.builder])
		project = create_project(f"Cards {self.suffix}", self.customer, ob_team=sales)["name"]
		quick_add_task("In hand", project, assignee=self.seller)
		quick_add_task("Ran late", project, assignee=self.seller, exp_end_date=add_days(today(), -2))
		theirs = create_project(f"Theirs {self.suffix}", self.customer, ob_team=other)["name"]
		quick_add_task("Not ours", theirs, assignee=self.builder)
		create_block(
			f"{today()} 09:00:00", f"{today()} 11:00:00", title="Client call", user=self.seller, project=project
		)

		cards = {row["name"]: row for row in get_team_overview()["teams"]}

		self.assertEqual(cards[sales]["stats"]["open_tasks"], 2)
		self.assertEqual(cards[sales]["stats"]["overdue"], 1)
		self.assertEqual(cards[sales]["stats"]["people"], 1)
		self.assertEqual(cards[sales]["stats"]["booked_hours"], 2.0)
		# Another team's work never lands on this card, whoever booked the hours.
		self.assertEqual(cards[other]["stats"]["open_tasks"], 1)
		self.assertEqual(cards[other]["stats"]["booked_hours"], 0)

	def test_a_team_in_use_is_not_deleted_by_accident(self):
		name = self._team("Busy", [self.builder])
		project = create_project(f"Busy project {self.suffix}", self.customer)["name"]
		quick_add_task("Their work", project, ob_team=name)

		self.assertRaises(frappe.ValidationError, delete_team, name)

	def test_only_managers_change_teams(self):
		frappe.set_user(self.builder)
		self.assertRaises(
			frappe.PermissionError, save_team, team_name=f"Rogue {self.suffix}", members=frappe.as_json([])
		)


class TestInternalWorkIsShorter(IntegrationTestCase):
	"""A client project is reviewed and signed off; our own work is simply done."""

	def setUp(self):
		frappe.set_user("Administrator")
		self.suffix = frappe.generate_hash(length=6)
		self.customer = frappe.get_doc(
			doctype="Customer", customer_name=f"Flow Client {self.suffix}", customer_type="Company"
		).insert().name

	def test_an_internal_project_needs_no_client(self):
		project = create_project(f"Our own {self.suffix}", customer=None, engagement="Internal")

		self.assertEqual(frappe.db.get_value("Project", project["name"], "engagement"), "Internal")

	def test_internal_work_is_started_and_finished(self):
		project = create_project(f"Internal {self.suffix}", customer=None, engagement="Internal")["name"]
		card = quick_add_task("Tidy the drive", project, assignee="Administrator")

		task = frappe.get_doc("Task", card["name"])
		self.assertEqual([action["to_status"] for action in allowed_transitions(task)], ["In Progress"])
		apply_transition(task, "In Progress")
		task.reload()
		self.assertEqual([action["label"] for action in allowed_transitions(task)], ["Mark done"])

		apply_transition(task, "Closed")

		task.reload()
		self.assertEqual(task.cycle_status, "Closed")
		self.assertEqual(task.status, "Completed")

	def test_internal_work_asks_for_no_review(self):
		project = create_project(f"No review {self.suffix}", customer=None, engagement="Internal")["name"]
		frappe.db.set_value("Project", project, "project_owner", "Administrator")
		card = quick_add_task("Internal chore", project, assignee="Administrator")

		task = frappe.get_doc("Task", card["name"])
		apply_transition(task, "In Progress")
		task.reload()
		apply_transition(task, "Closed")

		self.assertEqual(frappe.db.count("Task", {"ob_review_for": card["name"]}), 0)
		self.assertEqual(frappe.db.count("Client UAT Queue", {"task": card["name"]}), 0)

	def test_client_work_still_goes_the_long_way(self):
		project = create_project(f"Client {self.suffix}", self.customer)["name"]
		card = quick_add_task("Their report", project, assignee="Administrator")

		task = frappe.get_doc("Task", card["name"])
		apply_transition(task, "In Progress")
		task.reload()

		self.assertEqual(
			[action["to_status"] for action in allowed_transitions(task)], ["Submitted for Review"]
		)
		self.assertRaises(frappe.ValidationError, apply_transition, task, "Closed")
