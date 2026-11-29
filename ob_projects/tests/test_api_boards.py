import frappe
from frappe.tests import IntegrationTestCase

from ob_projects.api.blocks import create_block
from ob_projects.api.boards import get_client_board, get_resource_board, get_owner_queue, get_uat_queue, get_cycle_log, get_home_summary, get_schedule, get_delivery_pipeline, get_standup_radar


class TestBoardAPIs(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		# Ensure a default company exists for tests that create Projects
		if not frappe.db.exists("Company", "_Test Company"):
			frappe.get_doc({
				"doctype": "Company",
				"company_name": "_Test Company",
				"abbr": "TC",
				"default_currency": "USD"
			}).insert(ignore_permissions=True)

	def test_returns_tasks_for_customers_projects_only(self):
		customer = frappe.get_doc(
			doctype="Customer", customer_name="Board Test Customer", customer_type="Company"
		).insert()
		other_customer = frappe.get_doc(
			doctype="Customer", customer_name="Other Board Customer", customer_type="Company"
		).insert()

		project = frappe.get_doc(
			doctype="Project", project_name="Board Test Project", customer=customer.name
		).insert()
		other_project = frappe.get_doc(
			doctype="Project", project_name="Other Board Project", customer=other_customer.name
		).insert()

		task = frappe.get_doc(
			doctype="Task", subject="Board Test Task", project=project.name
		).insert()
		frappe.get_doc(
			doctype="Task", subject="Other Board Task", project=other_project.name
		).insert()

		result = get_client_board(customer=customer.name)

		names = [row["name"] for row in result]
		self.assertIn(task.name, names)
		self.assertEqual(len(result), 1)

	def test_returns_empty_list_when_customer_has_no_projects(self):
		customer = frappe.get_doc(
			doctype="Customer", customer_name="No Project Customer", customer_type="Company"
		).insert()
		self.assertEqual(get_client_board(customer=customer.name), [])

	def test_raises_permission_error_when_user_lacks_read_permission(self):
		# Create a customer
		customer = frappe.get_doc(
			doctype="Customer", customer_name="Permission Test Customer", customer_type="Company"
		).insert()

		# Create a test user with no roles (minimal permissions)
		test_user = frappe.get_doc(
			{
				"doctype": "User",
				"email": "test_no_permission@example.com",
				"first_name": "Test",
				"last_name": "NoPermission",
				"user_type": "Website User",
			}
		).insert(ignore_permissions=True)

		original_user = frappe.session.user
		try:
			# Switch to the test user (who has no read permission on the customer)
			frappe.set_user(test_user.email)

			# Verify that calling get_client_board raises PermissionError
			self.assertRaises(
				frappe.PermissionError, get_client_board, customer=customer.name
			)
		finally:
			# Always switch back to the original user to avoid leaking state
			frappe.set_user(original_user)

	def test_returns_only_tasks_assigned_to_user(self):
		from frappe.desk.form.assign_to import add as assign_to

		project = frappe.get_doc(
			doctype="Project", project_name="Resource Board Test Project"
		).insert()
		task = frappe.get_doc(
			doctype="Task", subject="Resource Board Test Task", project=project.name
		).insert()
		unassigned_task = frappe.get_doc(
			doctype="Task", subject="Unassigned Resource Task", project=project.name
		).insert()

		assign_to({"doctype": "Task", "name": task.name, "assign_to": [frappe.session.user]})

		result = get_resource_board(user=frappe.session.user)
		names = [row["name"] for row in result]

		self.assertIn(task.name, names)
		self.assertNotIn(unassigned_task.name, names)

	def test_raises_permission_error_when_accessing_another_users_board(self):
		# Create a test user with no roles (minimal permissions)
		test_user = frappe.get_doc(
			{
				"doctype": "User",
				"email": "test_resource_board_user@example.com",
				"first_name": "Test",
				"last_name": "ResourceBoard",
				"user_type": "Website User",
			}
		).insert(ignore_permissions=True)

		# Create another user whose board we'll try to access
		other_user = frappe.get_doc(
			{
				"doctype": "User",
				"email": "test_other_user@example.com",
				"first_name": "Other",
				"last_name": "User",
				"user_type": "Website User",
			}
		).insert(ignore_permissions=True)

		original_user = frappe.session.user
		try:
			# Switch to the test user (who has no System Manager role)
			frappe.set_user(test_user.email)

			# Verify that calling get_resource_board with another user's email raises PermissionError
			self.assertRaises(
				frappe.PermissionError, get_resource_board, user=other_user.email
			)
		finally:
			# Always switch back to the original user to avoid leaking state
			frappe.set_user(original_user)

	def test_owner_queue_only_shows_pending_review_states(self):
		project = frappe.get_doc(
			doctype="Project", project_name="Owner Queue Test Project", project_owner=frappe.session.user
		).insert()
		pending_task = frappe.get_doc(
			doctype="Task",
			subject="Owner Queue Pending Task",
			project=project.name,
			cycle_status="Submitted for Review",
		).insert()
		closed_task = frappe.get_doc(
			doctype="Task",
			subject="Owner Queue Closed Task",
			project=project.name,
			cycle_status="Closed",
		).insert()

		result = get_owner_queue(project_owner=frappe.session.user)
		names = [row["name"] for row in result]

		self.assertIn(pending_task.name, names)
		self.assertNotIn(closed_task.name, names)

	def test_raises_permission_error_when_accessing_another_owners_queue(self):
		# Create a test user with no roles (minimal permissions)
		test_user = frappe.get_doc(
			{
				"doctype": "User",
				"email": "test_owner_queue_user@example.com",
				"first_name": "Test",
				"last_name": "OwnerQueue",
				"user_type": "Website User",
			}
		).insert(ignore_permissions=True)

		# Create another user whose queue we'll try to access
		other_user = frappe.get_doc(
			{
				"doctype": "User",
				"email": "test_other_owner@example.com",
				"first_name": "Other",
				"last_name": "Owner",
				"user_type": "Website User",
			}
		).insert(ignore_permissions=True)

		original_user = frappe.session.user
		try:
			# Switch to the test user (who has no System Manager role)
			frappe.set_user(test_user.email)

			# Verify that calling get_owner_queue with another user's email raises PermissionError
			self.assertRaises(
				frappe.PermissionError, get_owner_queue, project_owner=other_user.email
			)
		finally:
			# Always switch back to the original user to avoid leaking state
			frappe.set_user(original_user)

	def test_uat_queue_only_shows_pending_entries(self):
		customer = frappe.get_doc(
			doctype="Customer", customer_name="UAT Queue Test Customer", customer_type="Company"
		).insert()
		project = frappe.get_doc(
			doctype="Project", project_name="UAT Queue Test Project", customer=customer.name
		).insert()
		task = frappe.get_doc(
			doctype="Task", subject="UAT Queue Test Task", project=project.name
		).insert()

		pending_entry = frappe.get_doc(
			doctype="Client UAT Queue",
			project=project.name,
			customer=customer.name,
			task=task.name,
		).insert()
		approved_entry = frappe.get_doc(
			doctype="Client UAT Queue",
			project=project.name,
			customer=customer.name,
			task=task.name,
			client_decision="Approved",
		).insert()

		result = get_uat_queue(customer=customer.name)
		names = [row["name"] for row in result]

		self.assertIn(pending_entry.name, names)
		self.assertNotIn(approved_entry.name, names)

		# Verify subject is included in the response
		pending_row = [row for row in result if row["name"] == pending_entry.name][0]
		self.assertEqual(pending_row["subject"], "UAT Queue Test Task")

	def test_uat_queue_scopes_by_customer(self):
		customer = frappe.get_doc(
			doctype="Customer", customer_name="UAT Queue Scope Test Customer", customer_type="Company"
		).insert()
		other_customer = frappe.get_doc(
			doctype="Customer", customer_name="Other UAT Queue Customer", customer_type="Company"
		).insert()

		project = frappe.get_doc(
			doctype="Project", project_name="UAT Queue Scope Test Project", customer=customer.name
		).insert()
		other_project = frappe.get_doc(
			doctype="Project", project_name="Other UAT Queue Project", customer=other_customer.name
		).insert()

		task = frappe.get_doc(
			doctype="Task", subject="UAT Queue Scope Test Task", project=project.name
		).insert()
		other_task = frappe.get_doc(
			doctype="Task", subject="Other UAT Queue Task", project=other_project.name
		).insert()

		# Pending entry for the customer we're querying
		customer_pending = frappe.get_doc(
			doctype="Client UAT Queue",
			project=project.name,
			customer=customer.name,
			task=task.name,
		).insert()

		# Pending entry for another customer (should not appear in results)
		other_customer_pending = frappe.get_doc(
			doctype="Client UAT Queue",
			project=other_project.name,
			customer=other_customer.name,
			task=other_task.name,
		).insert()

		result = get_uat_queue(customer=customer.name)
		names = [row["name"] for row in result]

		self.assertIn(customer_pending.name, names)
		self.assertNotIn(other_customer_pending.name, names)

	def test_uat_queue_raises_permission_error_without_customer_read_permission(self):
		# Create a customer
		customer = frappe.get_doc(
			doctype="Customer", customer_name="UAT Queue Permission Test Customer", customer_type="Company"
		).insert()

		# Create a test user with no roles (minimal permissions)
		test_user = frappe.get_doc(
			{
				"doctype": "User",
				"email": "test_uat_queue_user@example.com",
				"first_name": "Test",
				"last_name": "UATQueue",
				"user_type": "Website User",
			}
		).insert(ignore_permissions=True)

		original_user = frappe.session.user
		try:
			# Switch to the test user (who has no read permission on the customer)
			frappe.set_user(test_user.email)

			# Verify that calling get_uat_queue raises PermissionError
			self.assertRaises(
				frappe.PermissionError, get_uat_queue, customer=customer.name
			)
		finally:
			# Always switch back to the original user to avoid leaking state
			frappe.set_user(original_user)

	def test_cycle_log_ordered_oldest_first(self):
		project = frappe.get_doc(
			doctype="Project", project_name="Cycle Log Test Project"
		).insert()
		task = frappe.get_doc(
			doctype="Task", subject="Cycle Log Test Task", project=project.name
		).insert()

		first = frappe.get_doc(
			doctype="Task Cycle Log",
			task=task.name,
			to_status="Assigned",
			actor=frappe.session.user,
			actor_role="Team Member",
			timestamp="2026-01-01 09:00:00",
		).insert()
		second = frappe.get_doc(
			doctype="Task Cycle Log",
			task=task.name,
			from_status="Assigned",
			to_status="In Progress",
			actor=frappe.session.user,
			actor_role="Team Member",
			timestamp="2026-01-01 10:00:00",
		).insert()

		result = get_cycle_log(task_name=task.name)

		self.assertEqual([row["name"] for row in result], [first.name, second.name])

	def test_cycle_log_raises_permission_error_when_user_lacks_read_permission(self):
		# Create a task
		project = frappe.get_doc(
			doctype="Project", project_name="Cycle Log Permission Test Project"
		).insert()
		task = frappe.get_doc(
			doctype="Task", subject="Cycle Log Permission Test Task", project=project.name
		).insert()

		# Create a test user with no roles (minimal permissions)
		test_user = frappe.get_doc(
			{
				"doctype": "User",
				"email": "test_cycle_log_user@example.com",
				"first_name": "Test",
				"last_name": "CycleLog",
				"user_type": "Website User",
			}
		).insert(ignore_permissions=True)

		original_user = frappe.session.user
		try:
			# Switch to the test user (who has no read permission on the task)
			frappe.set_user(test_user.email)

			# Verify that calling get_cycle_log raises PermissionError
			self.assertRaises(
				frappe.PermissionError, get_cycle_log, task_name=task.name
			)
		finally:
			# Always switch back to the original user to avoid leaking state
			frappe.set_user(original_user)

	def test_home_summary_counts_and_completion_pct(self):
		project = frappe.get_doc(doctype="Project", project_name="Home Summary Test Project").insert()
		today = frappe.utils.today()
		yesterday = frappe.utils.add_days(today, -1)

		from frappe.desk.form.assign_to import add as assign_to

		due_task = frappe.get_doc(
			doctype="Task", subject="Due Today", project=project.name, planned_date=today
		).insert()
		assign_to({"doctype": "Task", "name": due_task.name, "assign_to": [frappe.session.user]})

		done_task = frappe.get_doc(
			doctype="Task",
			subject="Done Today",
			project=project.name,
			planned_date=today,
			cycle_status="Closed",
		).insert()
		assign_to({"doctype": "Task", "name": done_task.name, "assign_to": [frappe.session.user]})

		overdue_task = frappe.get_doc(
			doctype="Task", subject="Overdue", project=project.name, planned_date=yesterday
		).insert()
		assign_to({"doctype": "Task", "name": overdue_task.name, "assign_to": [frappe.session.user]})

		result = get_home_summary(user=frappe.session.user)

		self.assertEqual(result["due_today"], 1)
		self.assertEqual(result["completed_today"], 1)
		self.assertEqual(result["overdue"], 1)
		self.assertEqual(result["completion_pct"], 50.0)

	def test_a_task_the_client_approved_is_not_past_its_plan_date(self):
		suffix = frappe.generate_hash(length=6)
		project = frappe.get_doc(doctype="Project", project_name=f"Approved Plan {suffix}").insert()
		user = frappe.get_doc(
			doctype="User", email=f"approved-{suffix}@example.com", first_name="Approved", send_welcome_email=0
		).insert(ignore_permissions=True).name
		today = frappe.utils.today()

		from frappe.desk.form.assign_to import add as assign_to

		for subject, planned in (("Approved earlier", frappe.utils.add_days(today, -3)), ("Approved today", today)):
			task = frappe.get_doc(
				doctype="Task", subject=subject, project=project.name, planned_date=planned, cycle_status="Client Approved"
			).insert()
			assign_to({"doctype": "Task", "name": task.name, "assign_to": [user]})

		result = get_home_summary(user=user)

		self.assertEqual(result["overdue"], 0)
		self.assertEqual(result["due_today"], 0)
		self.assertEqual(result["completed_today"], 1)

	def test_my_day_holds_todays_blocks_and_what_needs_a_place(self):
		project = frappe.get_doc(doctype="Project", project_name="My Day Test Project").insert()
		today = frappe.utils.today()
		tomorrow = frappe.utils.add_days(today, 1)
		yesterday = frappe.utils.add_days(today, -1)

		from frappe.desk.form.assign_to import add as assign_to

		def task(subject, cycle_status="Assigned"):
			doc = frappe.get_doc(
				doctype="Task", subject=subject, project=project.name, cycle_status=cycle_status
			).insert()
			assign_to({"doctype": "Task", "name": doc.name, "assign_to": [frappe.session.user]})
			return doc

		worked_today = task("Today Task")
		create_block(f"{today} 09:00:00", f"{today} 10:00:00", task=worked_today.name)
		planned_tomorrow = task("Tomorrow Task")
		create_block(f"{tomorrow} 09:00:00", f"{tomorrow} 10:00:00", task=planned_tomorrow.name)
		started_yesterday = task("Still going", cycle_status="In Progress")
		create_block(f"{yesterday} 09:00:00", f"{yesterday} 10:00:00", task=started_yesterday.name)
		never_planned = task("Nowhere yet")

		day = get_schedule(date=today)

		self.assertEqual([block["task"] for block in day["blocks"]], [worked_today.name])
		# Yesterday's unfinished work asks to be placed again; tomorrow's already has a place.
		self.assertIn(started_yesterday.name, [row["name"] for row in day["carried_over"]])
		self.assertNotIn(planned_tomorrow.name, [row["name"] for row in day["carried_over"]])
		unscheduled = [row["name"] for row in day["unscheduled"]]
		self.assertIn(never_planned.name, unscheduled)
		self.assertNotIn(planned_tomorrow.name, unscheduled)
		self.assertNotIn(started_yesterday.name, unscheduled)

	def test_delivery_pipeline_groups_projects_by_stage(self):
		onboarding_project = frappe.get_doc(
			doctype="Project", project_name="Pipeline Onboarding Project", delivery_stage="Onboarding"
		).insert()
		delivery_project = frappe.get_doc(
			doctype="Project", project_name="Pipeline Delivery Project", delivery_stage="In Delivery"
		).insert()

		result = get_delivery_pipeline()

		self.assertIn("Onboarding", result)
		self.assertIn("In Delivery", result)
		onboarding_names = [p["name"] for p in result["Onboarding"]]
		delivery_names = [p["name"] for p in result["In Delivery"]]
		self.assertIn(onboarding_project.name, onboarding_names)
		self.assertIn(delivery_project.name, delivery_names)
		self.assertNotIn(delivery_project.name, onboarding_names)

	def test_delivery_pipeline_skips_unknown_stages(self):
		from ob_projects.api.boards import _known_delivery_stages

		# Create a project with a valid stage
		valid_project = frappe.get_doc(
			doctype="Project", project_name="Valid Stage Project", delivery_stage="Onboarding"
		).insert()

		# Create a project with an empty string stage (bypassing field default)
		invalid_project = frappe.get_doc(
			doctype="Project", project_name="Invalid Stage Project", delivery_stage="Onboarding"
		).insert()
		frappe.db.set_value("Project", invalid_project.name, "delivery_stage", "")

		result = get_delivery_pipeline()

		# Verify all expected keys are present
		known_stages = _known_delivery_stages()
		self.assertEqual(set(result.keys()), set(known_stages))

		# Verify the project with invalid stage does not appear anywhere
		for stage_projects in result.values():
			names = [p["name"] for p in stage_projects]
			self.assertNotIn(invalid_project.name, names)

		# Verify the project with valid stage does appear
		onboarding_names = [p["name"] for p in result["Onboarding"]]
		self.assertIn(valid_project.name, onboarding_names)

	def test_standup_radar_sorts_bounced_tasks_first(self):
		project = frappe.get_doc(doctype="Project", project_name="Standup Test Project").insert()
		today = frappe.utils.today()

		from frappe.desk.form.assign_to import add as assign_to

		def task(subject, **values):
			doc = frappe.get_doc(doctype="Task", subject=subject, project=project.name, **values).insert()
			assign_to({"doctype": "Task", "name": doc.name, "assign_to": [frappe.session.user]})
			create_block(f"{today} 09:00:00", f"{today} 10:00:00", task=doc.name)
			return doc

		low_bounce_task = task("Low Bounce", bounce_count=0)
		high_bounce_task = task("High Bounce", bounce_count=3)
		closed_task = task("Closed", cycle_status="Closed")

		result = get_standup_radar(user=frappe.session.user, date=today)
		names = [row["name"] for row in result]

		self.assertEqual(names[0], high_bounce_task.name)
		self.assertIn(low_bounce_task.name, names)
		self.assertNotIn(closed_task.name, names)

	def test_slipped_means_nothing_booked_since(self):
		project = frappe.get_doc(doctype="Project", project_name="Slip Test Project").insert()
		today = frappe.utils.today()
		earlier = frappe.utils.add_days(today, -3)

		from frappe.desk.form.assign_to import add as assign_to

		def task(subject):
			doc = frappe.get_doc(
				doctype="Task", subject=subject, project=project.name, cycle_status="In Progress"
			).insert()
			assign_to({"doctype": "Task", "name": doc.name, "assign_to": [frappe.session.user]})
			return doc

		left_behind = task("Left behind")
		create_block(f"{earlier} 09:00:00", f"{earlier} 10:00:00", task=left_behind.name)
		picked_up = task("Picked up again")
		create_block(f"{earlier} 09:00:00", f"{earlier} 10:00:00", task=picked_up.name)
		create_block(f"{today} 09:00:00", f"{today} 10:00:00", task=picked_up.name)

		reasons = {row["name"]: row["reasons"] for row in get_standup_radar(date=today)}

		self.assertIn("slipped", reasons[left_behind.name])
		# Worked again today, so it is on the plan, not behind it.
		self.assertNotIn("slipped", reasons[picked_up.name])
		self.assertEqual(reasons[picked_up.name], ["planned"])

	def test_raises_permission_error_when_accessing_another_users_standup_radar(self):
		# Create a test user with no roles (minimal permissions)
		test_user = frappe.get_doc(
			{
				"doctype": "User",
				"email": "test_standup_radar_user@example.com",
				"first_name": "Test",
				"last_name": "StandupRadar",
				"user_type": "Website User",
			}
		).insert(ignore_permissions=True)

		# Create another user whose radar we'll try to access
		other_user = frappe.get_doc(
			{
				"doctype": "User",
				"email": "test_other_standup_user@example.com",
				"first_name": "Other",
				"last_name": "StandupUser",
				"user_type": "Website User",
			}
		).insert(ignore_permissions=True)

		original_user = frappe.session.user
		try:
			# Switch to the test user (who has no System Manager role)
			frappe.set_user(test_user.email)

			# Verify that calling get_standup_radar with another user's email raises PermissionError
			self.assertRaises(
				frappe.PermissionError, get_standup_radar, user=other_user.email
			)
		finally:
			# Always switch back to the original user to avoid leaking state
			frappe.set_user(original_user)

	def test_raises_permission_error_when_accessing_another_users_home_summary(self):
		# Create a test user with no roles (minimal permissions)
		test_user = frappe.get_doc(
			{
				"doctype": "User",
				"email": "test_home_summary_user@example.com",
				"first_name": "Test",
				"last_name": "HomeSummary",
				"user_type": "Website User",
			}
		).insert(ignore_permissions=True)

		# Create another user whose summary we'll try to access
		other_user = frappe.get_doc(
			{
				"doctype": "User",
				"email": "test_other_home_user@example.com",
				"first_name": "Other",
				"last_name": "HomeUser",
				"user_type": "Website User",
			}
		).insert(ignore_permissions=True)

		original_user = frappe.session.user
		try:
			# Switch to the test user (who has no System Manager role)
			frappe.set_user(test_user.email)

			# Verify that calling get_home_summary with another user's email raises PermissionError
			self.assertRaises(
				frappe.PermissionError, get_home_summary, user=other_user.email
			)
		finally:
			# Always switch back to the original user to avoid leaking state
			frappe.set_user(original_user)

	def test_delivery_pipeline_raises_permission_error_without_project_read(self):
		# Create a test user with no roles (minimal permissions)
		test_user = frappe.get_doc(
			{
				"doctype": "User",
				"email": "test_delivery_pipeline_user@example.com",
				"first_name": "Test",
				"last_name": "DeliveryPipeline",
				"user_type": "Website User",
			}
		).insert(ignore_permissions=True)

		original_user = frappe.session.user
		try:
			# Switch to the test user (who has no Project read permission)
			frappe.set_user(test_user.email)

			# Verify that calling get_delivery_pipeline raises PermissionError
			self.assertRaises(frappe.PermissionError, get_delivery_pipeline)
		finally:
			# Always switch back to the original user to avoid leaking state
			frappe.set_user(original_user)

	def test_the_overdue_filter_leaves_out_work_with_no_due_date(self):
		from frappe.utils import add_days, today

		from ob_projects.api.boards import get_project_board

		project = frappe.get_doc(doctype="Project", project_name=f"Due filter {frappe.generate_hash(length=6)}").insert()
		late = frappe.get_doc(doctype="Task", subject="Late", project=project.name, exp_end_date=add_days(today(), -1)).insert()
		frappe.get_doc(doctype="Task", subject="Undated", project=project.name).insert()

		cards = get_project_board(project.name, filters=frappe.as_json({"due": "overdue"}))

		self.assertEqual([card.name for card in cards], [late.name])

	def test_a_projects_manager_opens_anyones_tasks_and_a_projects_user_does_not(self):
		from ob_projects.api.tasks import quick_add_task

		suffix = frappe.generate_hash(length=6)
		people = {}
		for name, role in (("lead", "Projects Manager"), ("dev", "Projects User"), ("peer", "Projects User")):
			user = frappe.get_doc(doctype="User", email=f"board-{name}-{suffix}@example.com", first_name=name.title(), send_welcome_email=0).insert(
				ignore_permissions=True
			)
			user.add_roles(role)
			people[name] = user.name
		project = frappe.get_doc(doctype="Project", project_name=f"Board People {suffix}").insert().name
		task = quick_add_task("Ledger import", project, assignee=people["dev"])["name"]

		try:
			frappe.set_user(people["lead"])
			self.assertEqual([card.name for card in get_resource_board(user=people["dev"])], [task])
			frappe.set_user(people["peer"])
			self.assertRaises(frappe.PermissionError, get_resource_board, user=people["dev"])
		finally:
			frappe.set_user("Administrator")
