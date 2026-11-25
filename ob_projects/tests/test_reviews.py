import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, today

from ob_projects.api.blocks import create_block, split_block
from ob_projects.api.boards import get_resource_board, get_schedule
from ob_projects.api.lifecycle import allowed_transitions, apply_transition
from ob_projects.api.tasks import quick_add_task


class TestReviewTasks(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		self.owner = self._user("owner")
		self.builder = self._user("builder")
		customer = frappe.get_doc(
			doctype="Customer", customer_name=f"Review Client {frappe.generate_hash(length=6)}", customer_type="Company"
		).insert()
		self.project = frappe.get_doc(
			doctype="Project",
			project_name=f"Review Project {frappe.generate_hash(length=6)}",
			customer=customer.name,
			project_owner=self.owner,
		).insert().name

	def _user(self, prefix):
		email = f"review-{prefix}-{frappe.generate_hash(length=6)}@example.com"
		frappe.get_doc(
			doctype="User", email=email, first_name=prefix.title(), send_welcome_email=0
		).insert(ignore_permissions=True)
		return email

	def _submit(self, card):
		task = frappe.get_doc("Task", card["name"])
		for status in ("In Progress", "Submitted for Review"):
			apply_transition(task, status)
			task.reload()
		return task

	def _reviews_for(self, card):
		return frappe.get_all(
			"Task", filters={"ob_review_for": card["name"]}, fields=["name", "subject", "cycle_status"]
		)

	def test_submitting_for_review_gives_the_owner_a_task(self):
		card = quick_add_task("Tax invoice format", self.project, assignee=self.builder)

		self._submit(card)

		[review] = self._reviews_for(card)
		self.assertEqual(review.subject, "Review: Tax invoice format")
		self.assertEqual(review.cycle_status, "Assigned")
		self.assertTrue(
			frappe.db.exists(
				"ToDo", {"reference_name": review.name, "allocated_to": self.owner, "status": "Open"}
			)
		)

	def test_approving_closes_the_review_task(self):
		card = quick_add_task("Approved work", self.project, assignee=self.builder)
		task = self._submit(card)

		apply_transition(task, "UAT Queued", actor_role="Project Owner")

		[review] = self._reviews_for(card)
		self.assertEqual(review.cycle_status, "Closed")

	def test_sending_back_closes_the_review_and_the_next_round_opens_a_new_one(self):
		card = quick_add_task("Bounced work", self.project, assignee=self.builder)
		task = self._submit(card)

		apply_transition(task, "Owner Rejected", reason="Numbers are off", actor_role="Project Owner")
		self.assertEqual([review.cycle_status for review in self._reviews_for(card)], ["Closed"])

		task.reload()
		apply_transition(task, "Submitted for Review")

		self.assertEqual(
			sorted(review.cycle_status for review in self._reviews_for(card)), ["Assigned", "Closed"]
		)

	def test_a_review_task_is_done_once_reviewed_and_never_goes_to_the_client(self):
		card = quick_add_task("Nested", self.project, assignee=self.builder)
		self._submit(card)
		[review] = self._reviews_for(card)
		review_task = frappe.get_doc("Task", review.name)

		apply_transition(review_task, "In Progress")
		review_task.reload()
		self.assertRaises(frappe.ValidationError, apply_transition, review_task, "Submitted for Review")
		apply_transition(review_task, "Closed")

		self.assertEqual(frappe.db.get_value("Task", review.name, "cycle_status"), "Closed")
		self.assertEqual(frappe.db.count("Task", {"ob_review_for": review.name}), 0)
		self.assertFalse(frappe.db.exists("Client UAT Queue", {"task": review.name}))

	def test_a_review_task_offers_only_start_and_done(self):
		card = quick_add_task("Offered actions", self.project, assignee=self.builder)
		self._submit(card)
		[review] = self._reviews_for(card)
		review_task = frappe.get_doc("Task", review.name)

		self.assertEqual(
			[action["to_status"] for action in allowed_transitions(review_task, "Administrator")], ["In Progress"]
		)
		apply_transition(review_task, "In Progress")
		review_task.reload()
		self.assertEqual(
			[action["to_status"] for action in allowed_transitions(review_task, "Administrator")], ["Closed"]
		)

	def test_a_review_task_has_no_due_date_of_its_own(self):
		card = quick_add_task("Dated work", self.project, assignee=self.builder, exp_end_date=add_days(today(), -2))
		self._submit(card)

		[review] = self._reviews_for(card)

		# The original's date is the builder's deadline, not the reviewer's: copied
		# across, every review of late work arrived already overdue.
		self.assertIsNone(frappe.db.get_value("Task", review.name, "exp_end_date"))

	def test_my_day_counts_reviews_instead_of_listing_them(self):
		card = quick_add_task("Waiting on the owner", self.project, assignee=self.builder)
		self._submit(card)
		own = quick_add_task("The owner's own work", self.project, assignee=self.owner)

		frappe.set_user(self.owner)
		schedule = get_schedule(today())

		self.assertEqual([task.name for task in schedule["unscheduled"]], [own["name"]])
		self.assertEqual(schedule["reviews"], 1)

	def test_my_tasks_leaves_reviews_to_the_review_queue(self):
		card = quick_add_task("Reviewed elsewhere", self.project, assignee=self.builder)
		self._submit(card)
		own = quick_add_task("Mine to do", self.project, assignee=self.owner)

		frappe.set_user(self.owner)

		self.assertEqual([task.name for task in get_resource_board()], [own["name"]])

	def test_reviews_can_be_switched_off(self):
		self._set_review_setting(0)
		try:
			card = quick_add_task("No review wanted", self.project, assignee=self.builder)
			self._submit(card)
			self.assertEqual(self._reviews_for(card), [])
		finally:
			self._set_review_setting(1)

	def _set_review_setting(self, value):
		frappe.db.set_single_value("OB Projects Settings", "create_review_tasks", value)
		frappe.clear_document_cache("OB Projects Settings", "OB Projects Settings")


class TestBlockSplitting(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		self.project = frappe.get_doc(
			doctype="Project", project_name=f"Split Project {frappe.generate_hash(length=6)}"
		).insert().name

	def test_a_block_splits_into_two_sittings(self):
		card = quick_add_task("Interrupted work", self.project, assignee="Administrator")
		block = create_block(f"{today()} 09:00:00", f"{today()} 12:00:00", task=card["name"])

		result = split_block(block["name"], f"{today()} 10:00:00")

		self.assertEqual(str(result["block"]["to_time"]), f"{today()} 10:00:00")
		self.assertEqual(str(result["rest"]["from_time"]), f"{today()} 10:00:00")
		self.assertEqual(str(result["rest"]["to_time"]), f"{today()} 12:00:00")
		self.assertEqual(result["rest"]["task"], card["name"])
		self.assertEqual(frappe.db.count("OB Time Entry", {"task": card["name"]}), 2)

	def test_a_block_only_splits_inside_itself(self):
		card = quick_add_task("Whole", self.project, assignee="Administrator")
		block = create_block(f"{today()} 09:00:00", f"{today()} 10:00:00", task=card["name"])

		self.assertRaises(frappe.ValidationError, split_block, block["name"], f"{today()} 11:00:00")


class TestUserPermissions(IntegrationTestCase):
	def test_a_task_owned_by_someone_else_stays_visible(self):
		"""A User Permission on User must not hide tasks: our own Link-to-User
		fields (project owner, who sent it back, who asked) opt out of them."""
		frappe.set_user("Administrator")
		viewer = f"perm-{frappe.generate_hash(length=6)}@example.com"
		owner = f"owner-{frappe.generate_hash(length=6)}@example.com"
		for email in (viewer, owner):
			user = frappe.get_doc(
				doctype="User", email=email, first_name="Perm Tester", send_welcome_email=0
			).insert(ignore_permissions=True)
			user.add_roles("Projects User", "Projects Manager")
		project = frappe.get_doc(
			doctype="Project",
			project_name=f"Perm Project {frappe.generate_hash(length=6)}",
			project_owner=owner,
		).insert()
		card = quick_add_task("Owned by someone else", project.name)
		frappe.get_doc(
			doctype="User Permission", user=viewer, allow="User", for_value=viewer
		).insert(ignore_permissions=True)

		frappe.set_user(viewer)
		try:
			names = frappe.get_list("Task", filters={"name": card["name"]}, pluck="name")
		finally:
			frappe.set_user("Administrator")

		self.assertEqual(names, [card["name"]])
