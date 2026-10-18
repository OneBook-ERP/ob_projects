from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import today

from ob_projects.api.blocks import create_block
from ob_projects.api.boards import get_schedule, waiting_cards
from ob_projects.api.lifecycle import transition_task
from ob_projects.api.projects import create_client, create_project, set_engagement
from ob_projects.api.tasks import quick_add_task
from ob_projects.api.teams import get_teams, save_team


def day_source(user, date, team=None):
	return [{"doctype": "ToDo", "name": "X", "title": "Call back", "group": "follow_ups", "url": "/crm/x"}]


def failing_source(user, date, team=None):
	raise RuntimeError("boom")


class TestOutsideApps(IntegrationTestCase):
	"""What other apps on the site, such as CRM, rely on."""

	def setUp(self):
		frappe.set_user("Administrator")

	def test_a_team_can_be_shared_outside_ob_projects(self):
		name = f"Shared {frappe.generate_hash(length=5)}"

		save_team(name, [], share_outside=1)

		team = next(row for row in get_teams()["teams"] if row["name"] == name)
		self.assertEqual(team["share_outside"], 1)

	def test_making_a_project_internal_sends_reviewed_work_back_to_its_assignee(self):
		client = create_client(f"Engagement {frappe.generate_hash(length=5)}")["name"]
		project = create_project("Going internal", client)["name"]
		task = quick_add_task("Waiting on review", project, assignee="Administrator")["name"]
		transition_task(task, "In Progress")
		transition_task(task, "Submitted for Review")

		result = set_engagement(project, "Internal")

		self.assertEqual(result["moved"], [task])
		self.assertEqual(frappe.db.get_value("Task", task, "cycle_status"), "In Progress")
		self.assertFalse(frappe.db.exists("Task", {"ob_review_for": task, "cycle_status": ["!=", "Closed"]}))
		# Back in the short flow, it can be finished.
		self.assertEqual(transition_task(task, "Closed"), "Closed")

	def test_client_work_needs_a_client(self):
		project = create_project(f"No client {frappe.generate_hash(length=5)}", None, engagement="Internal")["name"]

		self.assertRaises(frappe.ValidationError, set_engagement, project, "Client Project")

	def test_waiting_cards_are_the_tasks_my_day_lists(self):
		project = create_project(f"Waiting {frappe.generate_hash(length=5)}", None, engagement="Internal")["name"]
		task = quick_add_task("Needs a time", project, assignee="Administrator")["name"]

		waiting = waiting_cards("Administrator", today())
		schedule = get_schedule(today())

		self.assertIn(task, [row.name for row in waiting["unscheduled"]])
		self.assertEqual([row.name for row in waiting["unscheduled"]], [row.name for row in schedule["unscheduled"]])

	def test_other_apps_add_work_to_my_day_and_a_broken_one_is_skipped(self):
		sources = [f"{__name__}.failing_source", f"{__name__}.day_source"]
		real_get_hooks = frappe.get_hooks

		def get_hooks(hook=None, *args, **kwargs):
			return sources if hook == "ob_projects_day_sources" else real_get_hooks(hook, *args, **kwargs)

		with patch("frappe.get_hooks", side_effect=get_hooks):
			outside = get_schedule(today())["outside"]

		self.assertEqual([card["title"] for card in outside], ["Call back"])

	def test_a_block_booked_against_another_record_opens_its_page(self):
		todo = frappe.get_doc(doctype="ToDo", description="Follow up").insert()

		block = create_block(
			f"{today()} 09:00:00",
			f"{today()} 09:30:00",
			title="Follow up",
			reference_doctype="ToDo",
			reference_name=todo.name,
			reference_url=f"/app/todo/{todo.name}",
		)

		self.assertEqual((block.reference_doctype, block.reference_name), ("ToDo", todo.name))
		self.assertRaises(
			frappe.ValidationError,
			create_block,
			f"{today()} 10:00:00",
			f"{today()} 10:30:00",
			title="Off site",
			reference_doctype="ToDo",
			reference_name=todo.name,
			reference_url="https://example.com",
		)
