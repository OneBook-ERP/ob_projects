import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, today

from ob_projects.api.lifecycle import apply_transition
from ob_projects.api.tasks import quick_add_task
from ob_projects.api.timesheets import delete_time_entry, get_day, save_time_entry, submit_day
from ob_projects.setup_defaults import ensure_task_sizes, ensure_task_types, ensure_timesheet_defaults


def _company():
	if not frappe.db.exists("Company", "_Test Company"):
		frappe.get_doc(
			doctype="Company", company_name="_Test Company", abbr="TC", default_currency="USD"
		).insert(ignore_permissions=True)
	return "_Test Company"


class TestDayTimesheets(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		ensure_task_types()
		ensure_task_sizes()
		ensure_timesheet_defaults()

	def setUp(self):
		frappe.set_user("Administrator")
		self.suffix = frappe.generate_hash(length=6)
		self.user = self._member()
		customer = frappe.get_doc(
			doctype="Customer", customer_name=f"TS Client {self.suffix}", customer_type="Company"
		).insert()
		self.project = frappe.get_doc(
			doctype="Project", project_name=f"TS Project {self.suffix}", customer=customer.name
		).insert().name
		frappe.set_user(self.user)

	def tearDown(self):
		frappe.set_user("Administrator")

	def _member(self):
		email = f"ts-{self.suffix}@example.com"
		user = frappe.get_doc(
			doctype="User", email=email, first_name="Timesheet Tester", send_welcome_email=0
		).insert(ignore_permissions=True)
		user.add_roles("Projects User")
		if not frappe.db.exists("Gender", "Other"):
			frappe.get_doc(doctype="Gender", gender="Other").insert(ignore_permissions=True)
		frappe.get_doc(
			doctype="Employee",
			first_name="Timesheet Tester",
			gender="Other",
			date_of_birth="1990-01-01",
			date_of_joining="2024-01-01",
			company=_company(),
			status="Active",
			user_id=email,
			create_user_permission=0,
		).insert(ignore_permissions=True)
		return email

	def _task(self, subject, start, end, **values):
		return quick_add_task(
			subject,
			self.project,
			assignee=self.user,
			planned_start=f"{today()} {start}",
			planned_end=f"{today()} {end}",
			**values,
		)

	def test_the_day_reads_as_the_rows_it_would_submit(self):
		self._task("Morning work", "09:00:00", "11:00:00", task_type="Bug")
		save_time_entry("Standup", f"{today()} 11:00:00", f"{today()} 11:30:00")

		day = get_day(today())

		self.assertEqual([row["title"] for row in day["rows"]], ["Morning work", "Standup"])
		self.assertEqual(day["total_hours"], 2.5)
		self.assertEqual(day["rows"][0]["activity_type"], "Execution")
		self.assertTrue(day["rows"][0]["is_billable"])
		self.assertFalse(day["rows"][1]["is_billable"])
		self.assertIsNone(day["timesheet"])

	def test_submitting_writes_one_timesheet_for_the_day(self):
		card = self._task("Billable work", "09:00:00", "10:30:00", task_type="Bug")
		save_time_entry("Admin", f"{today()} 16:00:00", f"{today()} 16:30:00")

		day = submit_day(today(), note="Good day")

		timesheet = frappe.get_doc("Timesheet", day["timesheet"]["name"])
		self.assertEqual(timesheet.docstatus, 1)
		self.assertEqual(timesheet.total_hours, 2.0)
		self.assertEqual(str(timesheet.start_date), today())
		self.assertEqual([row.task for row in timesheet.time_logs], [card["name"], None])
		self.assertEqual([row.activity_type for row in timesheet.time_logs], ["Execution", "Execution"])
		self.assertEqual(frappe.db.get_value("Task", card["name"], "actual_time"), 1.5)

	def test_a_task_type_is_logged_as_its_mapped_activity(self):
		self._task("Training session", "09:00:00", "10:00:00", task_type="Training")

		day = get_day(today())

		self.assertEqual(day["rows"][0]["activity_type"], "Communication")

	def test_a_task_of_its_own_overrides_the_mapping(self):
		card = self._task("Planned out", "09:00:00", "10:00:00", task_type="Bug")
		frappe.db.set_value("Task", card["name"], "ob_activity_type", "Planning")

		self.assertEqual(get_day(today())["rows"][0]["activity_type"], "Planning")

	def test_only_a_closed_task_is_marked_completed(self):
		open_task = self._task("Still going", "09:00:00", "10:00:00")
		closed = self._task("Finished", "10:00:00", "11:00:00")
		frappe.set_user("Administrator")
		task = frappe.get_doc("Task", closed["name"])
		for status in ("In Progress", "Submitted for Review", "UAT Queued", "Client Approved", "Closed"):
			apply_transition(task, status, actor_role="Client" if status == "Client Approved" else "Project Owner")
			task.reload()
		frappe.set_user(self.user)

		rows = {row["title"]: row for row in get_day(today())["rows"]}

		self.assertFalse(rows["Still going"]["completed"])
		self.assertTrue(rows["Finished"]["completed"])
		# The open task keeps its assignee: ERPNext closes assignments on completion.
		self.assertTrue(
			frappe.db.exists("ToDo", {"reference_name": open_task["name"], "allocated_to": self.user, "status": "Open"})
		)

	def test_overlapping_blocks_still_submit(self):
		self._task("Long job", "09:00:00", "12:00:00")
		self._task("Interrupt", "10:00:00", "10:30:00")

		day = submit_day(today())

		self.assertEqual(day["timesheet"]["status"], "Submitted")
		self.assertEqual(len(frappe.get_doc("Timesheet", day["timesheet"]["name"]).time_logs), 2)

	def test_hours_on_the_same_task_add_up_across_days(self):
		card = self._task("Spans two days", "09:00:00", "13:00:00")
		submit_day(today())
		self.assertEqual(frappe.db.get_value("Task", card["name"], "actual_time"), 4.0)

		tomorrow = add_days(today(), 1)
		frappe.db.set_value(
			"Task",
			card["name"],
			{
				"planned_date": tomorrow,
				"planned_start": f"{tomorrow} 09:00:00",
				"planned_end": f"{tomorrow} 11:00:00",
			},
		)

		submit_day(tomorrow)

		self.assertEqual(frappe.db.get_value("Task", card["name"], "actual_time"), 6.0)
		self.assertEqual(frappe.db.count("Timesheet", {"user": self.user, "docstatus": 1}), 2)

	def test_a_day_can_only_be_submitted_once(self):
		self._task("One and done", "09:00:00", "10:00:00")
		submit_day(today())

		self.assertRaises(frappe.ValidationError, submit_day, today())

	def test_an_empty_day_has_nothing_to_submit(self):
		self.assertRaises(frappe.ValidationError, submit_day, today())

	def test_logged_time_can_be_changed_and_removed_until_it_is_submitted(self):
		day = save_time_entry("Interview", f"{today()} 14:00:00", f"{today()} 15:00:00")
		entry = day["entries"][0]

		day = save_time_entry("Interview round 2", f"{today()} 14:00:00", f"{today()} 14:30:00", name=entry["name"])
		self.assertEqual(day["entries"][0]["title"], "Interview round 2")
		self.assertEqual(day["total_hours"], 0.5)

		day = delete_time_entry(entry["name"])
		self.assertEqual(day["entries"], [])

	def test_submitted_time_is_left_to_desk(self):
		save_time_entry("Support call", f"{today()} 15:00:00", f"{today()} 15:30:00")
		day = submit_day(today())
		entry = day["entries"][0]

		self.assertEqual(entry["timesheet"], day["timesheet"]["name"])
		self.assertRaises(frappe.ValidationError, delete_time_entry, entry["name"])
