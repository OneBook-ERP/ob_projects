import frappe
from frappe.tests import IntegrationTestCase

from ob_projects.api.access import customer_for_user
from ob_projects.api.meta import get_board_meta, search
from ob_projects.api.projects import create_client, create_project, set_delivery_stage


class TestProjectAPIs(IntegrationTestCase):
	def test_create_client_with_contact_links_customer(self):
		email = f"client-{frappe.generate_hash(length=6)}@example.com"

		client = create_client("Northwind Traders", short_name="NWT", contact_name="Nina", contact_email=email)

		self.assertEqual(client["short_name"], "NWT")
		self.assertEqual(customer_for_user(email), client["name"])

	def test_create_project_defaults_owner_and_stage(self):
		client = create_client(f"Project Client {frappe.generate_hash(length=6)}")

		project = create_project("Rollout", client["name"])

		self.assertEqual(project["project_owner"], frappe.session.user)
		self.assertEqual(project["delivery_stage"], "Onboarding")

	def test_set_delivery_stage_validates_stage(self):
		client = create_client(f"Stage Client {frappe.generate_hash(length=6)}")
		project = create_project("Stage Project", client["name"])

		self.assertEqual(set_delivery_stage(project["name"], "UAT"), "UAT")
		self.assertRaises(frappe.ValidationError, set_delivery_stage, project["name"], "Somewhere")

	def test_meta_and_search_return_created_records(self):
		client = create_client(f"Searchable Zebra {frappe.generate_hash(length=6)}")

		meta = get_board_meta()
		self.assertIn("Report", meta["task_types"])
		self.assertIn(client["name"], [row.name for row in meta["customers"]])
		self.assertIn(client["name"], [row.name for row in search("Searchable Zebra")["customers"]])

	def test_outsider_cannot_create(self):
		outsider = frappe.get_doc(
			doctype="User", email="projects-outsider@example.com", first_name="Out", user_type="Website User", send_welcome_email=0
		).insert(ignore_permissions=True)

		original_user = frappe.session.user
		try:
			frappe.set_user(outsider.name)
			self.assertRaises(frappe.PermissionError, create_client, "Nope")
			self.assertRaises(frappe.PermissionError, get_board_meta)
		finally:
			frappe.set_user(original_user)


class TestProjectEffort(IntegrationTestCase):
	"""The estimate a project was sold as, and how fast it is being used up."""

	def setUp(self):
		frappe.set_user("Administrator")
		self.customer = frappe.get_doc(
			doctype="Customer", customer_name=f"Effort Client {frappe.generate_hash(length=6)}", customer_type="Company"
		).insert().name

	def _pipeline_card(self, project):
		from ob_projects.api.boards import get_delivery_pipeline

		for cards in get_delivery_pipeline().values():
			for card in cards:
				if card["name"] == project:
					return card
		return None

	def test_a_project_keeps_the_hours_it_was_estimated_at(self):
		from ob_projects.api.projects import create_project

		project = create_project(f"Estimated {frappe.generate_hash(length=5)}", self.customer, estimated_hours=80)

		self.assertEqual(frappe.db.get_value("Project", project["name"], "estimated_hours"), 80)
		self.assertEqual(self._pipeline_card(project["name"])["estimated_hours"], 80)

	def test_the_card_counts_booked_hours_before_they_are_submitted(self):
		from frappe.utils import today

		from ob_projects.api.blocks import create_block
		from ob_projects.api.projects import create_project
		from ob_projects.api.tasks import quick_add_task

		project = create_project(f"Booked {frappe.generate_hash(length=5)}", self.customer, estimated_hours=10)
		task = quick_add_task("Some work", project["name"], assignee="Administrator")
		create_block(f"{today()} 09:00:00", f"{today()} 11:00:00", task=task["name"])

		card = self._pipeline_card(project["name"])

		self.assertEqual(card["booked_hours"], 2)
		# Nothing is logged until the day goes to a timesheet.
		self.assertEqual(card["logged_hours"], 0)


class TestProjectAndClientStatus(IntegrationTestCase):
	"""What the Projects and Clients pages say about how things are going."""

	def setUp(self):
		frappe.set_user("Administrator")
		self.client = create_client(f"Status Client {frappe.generate_hash(length=6)}")["name"]

	def _project(self, name):
		from ob_projects.api.projects import get_projects

		return next(row for row in get_projects() if row["name"] == name)

	def _client(self):
		from ob_projects.api.projects import get_clients

		return next(row for row in get_clients() if row["name"] == self.client)

	def test_a_client_with_no_projects_is_new(self):
		self.assertEqual(self._client()["status"], "new")

	def test_a_project_past_its_go_live_is_overdue(self):
		from frappe.utils import add_days, today

		project = create_project("Late", self.client, expected_end_date=add_days(today(), -1))

		self.assertEqual(self._project(project["name"])["health"], "overdue")
		self.assertEqual(self._client()["projects_overdue"], 1)

	def test_a_project_with_no_tasks_has_not_started(self):
		project = create_project("Empty", self.client)

		self.assertEqual(self._project(project["name"])["health"], "not_started")

	def test_a_client_is_as_far_along_as_its_furthest_running_project(self):
		create_project("Starting", self.client)
		self.assertEqual(self._client()["status"], "onboarding")

		later = create_project("Testing", self.client)
		set_delivery_stage(later["name"], "UAT")
		self.assertEqual(self._client()["status"], "in_uat")

	def test_a_client_whose_projects_are_all_closed_is_completed(self):
		project = create_project("Done", self.client)
		set_delivery_stage(project["name"], "Closed")

		client = self._client()

		self.assertEqual(client["status"], "completed")
		self.assertEqual(client["projects_running"], 0)
		self.assertEqual(self._project(project["name"])["health"], "closed")


class TestProjectBoard(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")

	def test_an_internal_project_has_a_board_of_its_own(self):
		from ob_projects.api.boards import get_project_board
		from ob_projects.api.tasks import quick_add_task

		project = create_project(f"Internal {frappe.generate_hash(length=5)}", None, engagement="Internal")
		task = quick_add_task("Tidy the wiki", project["name"])

		self.assertEqual(project["engagement"], "Internal")
		self.assertEqual([row["name"] for row in get_project_board(project["name"])], [task["name"]])
