import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, today

from ob_projects.api.concurrency import retry_on_conflict
from ob_projects.api.lifecycle import transition_task
from ob_projects.api.meta import get_board_meta
from ob_projects.api.settings import get_workspace_settings, save_task_sizes, save_task_types, save_working_hours
from ob_projects.api.tasks import (
	assign_and_schedule,
	assign_task,
	delete_task,
	get_task_detail,
	quick_add_task,
	request_clarification,
	resolve_clarification,
	update_task,
)
from ob_projects.notifications import NOTIFICATION_TYPE, ensure_notification_type
from ob_projects.setup_defaults import ensure_settings, ensure_task_sizes, ensure_task_types


def _member(prefix, roles=("Projects User",)):
	email = f"extras-{prefix}-{frappe.generate_hash(length=6)}@example.com"
	user = frappe.get_doc(doctype="User", email=email, first_name=prefix.title(), send_welcome_email=0).insert(ignore_permissions=True)
	user.add_roles(*roles)
	if not frappe.db.exists("Gender", "Other"):
		frappe.get_doc(doctype="Gender", gender="Other").insert(ignore_permissions=True)
	frappe.get_doc(
		doctype="Employee", first_name=prefix.title(), gender="Other", date_of_birth="1990-01-01",
		date_of_joining="2024-01-01", company=frappe.get_all("Company", pluck="name", limit=1)[0],
		status="Active", user_id=email, create_user_permission=0,
	).insert(ignore_permissions=True)
	return email


class TestTaskExtras(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		ensure_task_types()
		ensure_task_sizes()
		ensure_settings()
		ensure_notification_type()

	def setUp(self):
		frappe.set_user("Administrator")
		customer = frappe.get_doc(
			doctype="Customer", customer_name=f"Extras Client {frappe.generate_hash(length=6)}", customer_type="Company"
		).insert()
		self.owner = _member("owner", ("Projects User", "Projects Manager"))
		self.project = frappe.get_doc(
			doctype="Project", project_name=f"Extras {frappe.generate_hash(length=6)}", customer=customer.name, project_owner=self.owner
		).insert().name

	def tearDown(self):
		frappe.set_user("Administrator")

	def _assignees(self, task_name):
		return sorted(frappe.get_all("ToDo", filters={"reference_type": "Task", "reference_name": task_name, "status": "Open"}, pluck="allocated_to"))

	def test_multiple_assignees_on_create_and_update(self):
		ana, ben, cy = _member("ana"), _member("ben"), _member("cy")

		card = quick_add_task("Shared work", self.project, assignees=[ana, ben])
		self.assertEqual(card["cycle_status"], "Assigned")
		self.assertEqual(self._assignees(card["name"]), sorted([ana, ben]))

		card = assign_task(card["name"], assignees=[ben, cy])
		self.assertEqual(self._assignees(card["name"]), sorted([ben, cy]))
		self.assertEqual(len(card["assignees"]), 2)

	def test_team_drag_swaps_only_the_person_moved_from(self):
		ana, ben, cy = _member("ana"), _member("ben"), _member("cy")
		card = quick_add_task("Pair task", self.project, assignees=[ana, ben])

		assign_and_schedule(card["name"], cy, f"{today()} 10:00:00", f"{today()} 11:00:00", from_user=ana)

		self.assertEqual(self._assignees(card["name"]), sorted([ben, cy]))

	def test_priority_and_size_set_expected_time(self):
		card = quick_add_task("Sized", self.project, priority="High", task_size="L")
		self.assertEqual((card["priority"], card["task_size"], card["size_minutes"]), ("High", "L", 120))
		self.assertEqual(frappe.db.get_value("Task", card["name"], "expected_time"), 2)

		update_task(card["name"], {"task_size": "XS", "priority": "Urgent"})
		self.assertEqual(frappe.db.get_value("Task", card["name"], "expected_time"), 0.25)
		self.assertRaises(frappe.ValidationError, update_task, card["name"], {"priority": "Whenever"})

	def test_delete_removes_history_and_is_limited_to_owner_or_creator(self):
		builder = _member("builder")
		card = quick_add_task("Delete me", self.project, assignees=[builder])
		transition_task(card["name"], "In Progress")

		frappe.set_user(builder)
		self.assertFalse(get_task_detail(card["name"])["can_delete"])
		self.assertRaises(frappe.PermissionError, delete_task, card["name"])

		frappe.set_user(self.owner)
		self.assertTrue(get_task_detail(card["name"])["can_delete"])
		delete_task(card["name"])
		self.assertFalse(frappe.db.exists("Task", card["name"]))
		self.assertEqual(frappe.db.count("Task Cycle Log", {"task": card["name"]}), 0)
		self.assertEqual(frappe.db.count("ToDo", {"reference_type": "Task", "reference_name": card["name"]}), 0)

	def test_clarification_request_and_answer_notify_the_right_people(self):
		builder = _member("builder")
		card = quick_add_task("Unclear", self.project, assignees=[builder])

		frappe.set_user(builder)
		card = request_clarification(card["name"], "Which GST rate applies to exports?")
		self.assertEqual((card["needs_clarification"], card["clarification_question"]), (1, "Which GST rate applies to exports?"))
		self.assertTrue(frappe.db.exists("Notification Log", {"for_user": self.owner, "type": NOTIFICATION_TYPE, "document_name": card["name"]}))
		self.assertRaises(frappe.ValidationError, request_clarification, card["name"], "  ")

		frappe.set_user(self.owner)
		card = resolve_clarification(card["name"], "Zero-rated, use the export template.")
		self.assertEqual(card["needs_clarification"], 0)
		answered = frappe.get_all("Notification Log", filters={"for_user": builder, "type": NOTIFICATION_TYPE, "document_name": card["name"]}, pluck="email_content")
		self.assertTrue(any("export template" in (content or "") for content in answered))

	def test_second_send_back_keeps_a_manual_clarification(self):
		builder = _member("builder")
		card = quick_add_task("Flagged", self.project, assignees=[builder])
		request_clarification(card["name"], "Scope?")
		for _ in range(1):
			transition_task(card["name"], "In Progress")
			transition_task(card["name"], "Submitted for Review")
			transition_task(card["name"], "Owner Rejected", "Not yet")
		self.assertEqual(frappe.db.get_value("Task", card["name"], "needs_clarification"), 1)

	def test_meta_lists_sizes_priorities_and_linked_types(self):
		meta = get_board_meta()
		self.assertEqual([row.size for row in meta["task_sizes"]][:5], ["XS", "S", "M", "L", "XL"])
		self.assertIn("Urgent", meta["priorities"])
		self.assertIn("Report", meta["task_types"])
		self.assertIn("Sales", [row.module_name for row in meta["modules"]])

	def test_resizing_the_task_stretches_the_block_it_occupies(self):
		card = quick_add_task(
			"Sized on the timeline",
			self.project,
			task_size="M",
			planned_start=f"{today()} 09:00:00",
			planned_end=f"{today()} 10:00:00",
		)

		update_task(card["name"], {"task_size": "L"})

		task = frappe.db.get_value("Task", card["name"], ["planned_start", "planned_end"], as_dict=True)
		self.assertEqual(str(task.planned_start), f"{today()} 09:00:00")
		self.assertEqual(str(task.planned_end), f"{today()} 11:00:00")

	def test_an_unscheduled_task_is_not_given_a_slot_by_its_size(self):
		card = quick_add_task("Sized but unplanned", self.project, task_size="M")

		update_task(card["name"], {"task_size": "L"})

		task = frappe.db.get_value("Task", card["name"], ["planned_start", "planned_end"], as_dict=True)
		self.assertIsNone(task.planned_start)
		self.assertIsNone(task.planned_end)

	def test_moving_the_planned_day_carries_the_time_and_length(self):
		card = quick_add_task(
			"Moves day",
			self.project,
			planned_start=f"{today()} 14:00:00",
			planned_end=f"{today()} 15:30:00",
		)
		tomorrow = add_days(today(), 1)

		update_task(card["name"], {"planned_date": tomorrow})

		task = frappe.db.get_value("Task", card["name"], ["planned_date", "planned_start", "planned_end"], as_dict=True)
		self.assertEqual(str(task.planned_date), tomorrow)
		self.assertEqual(str(task.planned_start), f"{tomorrow} 14:00:00")
		self.assertEqual(str(task.planned_end), f"{tomorrow} 15:30:00")

	def test_clearing_the_planned_day_takes_the_task_off_the_timeline(self):
		card = quick_add_task("Planned then not", self.project, planned_start=f"{today()} 09:00:00", planned_end=f"{today()} 10:00:00")

		update_task(card["name"], {"planned_date": None})

		task = frappe.db.get_value("Task", card["name"], ["planned_date", "planned_start", "planned_end"], as_dict=True)
		self.assertIsNone(task.planned_date)
		self.assertIsNone(task.planned_start)
		self.assertIsNone(task.planned_end)


class TestWorkspaceSettings(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		ensure_task_types()
		ensure_task_sizes()
		ensure_settings()

	def tearDown(self):
		frappe.set_user("Administrator")

	def test_only_managers_can_change_settings(self):
		member = _member("member")
		frappe.set_user(member)
		self.assertFalse(get_workspace_settings()["can_manage"])
		self.assertRaises(frappe.PermissionError, save_working_hours, 8, 17, 7, True)

	def test_working_hours_are_validated_and_saved(self):
		settings = save_working_hours(8, 17, 7.5, False)
		self.assertEqual((settings["workday_start_hour"], settings["workday_end_hour"], settings["capacity_hours"], settings["daily_digest"]), (8, 17, 7.5, False))
		self.assertRaises(frappe.ValidationError, save_working_hours, 18, 9, 8, True)
		self.assertRaises(frappe.ValidationError, save_working_hours, 9, 12, 8, True)
		save_working_hours(9, 18, 8, True)

	def test_size_rename_follows_tasks_and_in_use_sizes_cannot_be_removed(self):
		customer = frappe.get_doc(doctype="Customer", customer_name=f"Size Client {frappe.generate_hash(length=6)}", customer_type="Company").insert()
		project = frappe.get_doc(doctype="Project", project_name=f"Size {frappe.generate_hash(length=6)}", customer=customer.name).insert().name
		card = quick_add_task("Uses M", project, task_size="M")

		sizes = get_workspace_settings()["task_sizes"]
		renamed = [{**row, "size": "Medium"} if row["name"] == "M" else row for row in sizes]
		save_task_sizes(renamed)
		self.assertEqual(frappe.db.get_value("Task", card["name"], "task_size"), "Medium")

		without_medium = [row for row in get_workspace_settings()["task_sizes"] if row["name"] != "Medium"]
		self.assertRaises(frappe.ValidationError, save_task_sizes, without_medium)

		restored = [{**row, "size": "M"} if row["name"] == "Medium" else row for row in get_workspace_settings()["task_sizes"]]
		save_task_sizes(restored)

	def test_task_types_add_and_remove_unused(self):
		types = get_workspace_settings()["task_types"]
		label = f"Data Migration {frappe.generate_hash(length=4)}"
		save_task_types([*types, {"label": label, "description": "Moving legacy data"}])
		self.assertTrue(frappe.db.exists("Task Type", label))

		save_task_types([row for row in get_workspace_settings()["task_types"] if row["name"] != label])
		self.assertFalse(frappe.db.exists("Task Type", label))


class TestRetryOnConflict(IntegrationTestCase):
	def test_retries_after_a_write_conflict(self):
		calls = []

		@retry_on_conflict
		def flaky():
			calls.append(1)
			if len(calls) == 1:
				raise frappe.QueryDeadlockError("1020")
			return "saved"

		self.assertEqual(flaky(), "saved")
		self.assertEqual(len(calls), 2)

	def test_gives_up_with_a_readable_message(self):
		@retry_on_conflict
		def always_conflicts():
			raise frappe.QueryDeadlockError("1020")

		self.assertRaises(frappe.ValidationError, always_conflicts)
