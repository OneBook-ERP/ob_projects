from datetime import datetime
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import get_datetime

from ob_projects.api import blocks
from ob_projects.api.blocks import add_block
from ob_projects.api.lifecycle import start_work
from ob_projects.api.tasks import quick_add_task
from ob_projects.setup_defaults import ensure_timesheet_defaults
from ob_projects.tests.test_teams import _company

# A Monday, well ahead of anything on the test site.
MONDAY = datetime(2031, 3, 3)


def at(day_offset, hour, minute=0):
	return MONDAY.replace(day=MONDAY.day + day_offset, hour=hour, minute=minute)


class TestStartWork(IntegrationTestCase):
	"""Start work puts the person on the task and the task into their day."""

	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		ensure_timesheet_defaults()

	def setUp(self):
		frappe.set_user("Administrator")
		self.suffix = frappe.generate_hash(length=6)
		for field, value in (("workday_start_hour", 9), ("workday_end_hour", 18), ("working_days_per_week", 6)):
			frappe.db.set_single_value("OB Projects Settings", field, value)
		frappe.clear_document_cache("OB Projects Settings", "OB Projects Settings")
		self.project = frappe.get_doc(doctype="Project", project_name=f"Start Project {self.suffix}").insert().name
		self.me = f"starter-{self.suffix}@example.com"
		frappe.get_doc(doctype="User", email=self.me, first_name="Starter", send_welcome_email=0).insert(
			ignore_permissions=True
		).add_roles("Projects User")
		if not frappe.db.exists("Gender", "Other"):
			frappe.get_doc(doctype="Gender", gender="Other").insert(ignore_permissions=True)
		frappe.get_doc(
			doctype="Employee",
			first_name="Starter",
			gender="Other",
			date_of_birth="1990-01-01",
			date_of_joining="2024-01-01",
			company=_company(),
			status="Active",
			user_id=self.me,
			create_user_permission=0,
		).insert(ignore_permissions=True)
		if not frappe.db.exists("Task Size", "M"):
			frappe.get_doc(doctype="Task Size", size="M", minutes=60).insert(ignore_permissions=True)

	def tearDown(self):
		frappe.set_user("Administrator")

	def _start(self, now, task=None):
		task = task or quick_add_task("Build the export", self.project, task_size="M")["name"]
		frappe.set_user(self.me)
		with patch.object(blocks, "now_datetime", return_value=now):
			result = start_work(task)
		frappe.set_user("Administrator")
		return task, result

	def test_starting_puts_you_on_the_task_and_books_its_size_at_the_next_free_stretch(self):
		frappe.set_user(self.me)
		add_block(at(0, 10, 15), at(0, 11), title="Standup")
		frappe.set_user("Administrator")

		task, result = self._start(at(0, 10, 7))

		self.assertEqual(result["status"], "In Progress")
		self.assertTrue(frappe.db.exists("ToDo", {"reference_name": task, "allocated_to": self.me, "status": "Open"}))
		# 10:15 is the next quarter hour, but standup holds it; an hour fits from 11:00.
		self.assertEqual(
			(get_datetime(result["block"]["from_time"]), get_datetime(result["block"]["to_time"])), (at(0, 11), at(0, 12))
		)

	def test_late_in_the_day_it_goes_to_the_next_working_morning(self):
		# Saturday evening, on a six-day week: Sunday is skipped.
		_task, result = self._start(at(5, 17, 30))

		self.assertEqual(get_datetime(result["block"]["from_time"]), at(7, 9))

	def test_work_already_booked_ahead_is_not_booked_again(self):
		task = quick_add_task("Build the import", self.project, assignee=self.me)["name"]
		frappe.set_user(self.me)
		add_block(at(1, 14), at(1, 15), task=task)
		frappe.set_user("Administrator")

		_task, result = self._start(at(0, 10), task=task)

		self.assertIsNone(result["block"])
		self.assertEqual(frappe.db.count("OB Time Entry", {"task": task}), 1)

	def test_an_image_pasted_into_a_new_task_is_attached_to_it(self):
		frappe.set_user(self.me)
		image = frappe.get_doc(
			doctype="File", file_name=f"shot-{self.suffix}.png", content=b"png", is_private=1
		).insert(ignore_permissions=True)
		task = quick_add_task(
			"With a screenshot", self.project, description=f'<p>See <img src="{image.file_url}"></p>'
		)["name"]
		frappe.set_user("Administrator")

		self.assertEqual(
			frappe.db.get_value("File", image.name, ["attached_to_doctype", "attached_to_name"]), ("Task", task)
		)


class TestLoggingTimeOnTasks(IntegrationTestCase):
	"""Log time lists every open task you are on, planned or not."""

	setUpClass = TestStartWork.setUpClass
	setUp = TestStartWork.setUp
	tearDown = TestStartWork.tearDown
	_start = TestStartWork._start

	def test_a_task_already_in_your_day_can_still_be_logged_in_quarter_hours(self):
		task, _result = self._start(at(0, 10))
		done = quick_add_task("Finished already", self.project, assignees=[self.me])["name"]
		frappe.db.set_value("Task", done, "cycle_status", "Closed")

		frappe.set_user(self.me)
		self.assertEqual([row.name for row in blocks.loggable_tasks()], [task])
		add_block(at(0, 14), at(0, 14, 15), task=task)
		add_block(at(0, 14, 15), at(0, 14, 30), task=task)
		self.assertEqual(frappe.db.count("OB Time Entry", {"task": task, "user": self.me}), 3)
