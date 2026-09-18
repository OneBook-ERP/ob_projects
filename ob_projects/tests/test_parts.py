import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import today

from ob_projects.api.blocks import create_block
from ob_projects.api.boards import get_client_board
from ob_projects.api.lifecycle import allowed_transitions, apply_transition
from ob_projects.api.parts import add_part, get_parts, remove_part, split_task
from ob_projects.api.tasks import quick_add_task


class TestParts(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		self.people = [self._member(name) for name in ("Surya", "Harris", "Kumar")]
		self.customer = frappe.get_doc(
			doctype="Customer", customer_name=f"Parts Client {frappe.generate_hash(length=6)}", customer_type="Company"
		).insert().name
		self.project = frappe.get_doc(
			doctype="Project",
			project_name=f"Parts Project {frappe.generate_hash(length=6)}",
			customer=self.customer,
			project_owner="Administrator",
		).insert().name

	def _member(self, name):
		email = f"parts-{name.lower()}-{frappe.generate_hash(length=5)}@example.com"
		user = frappe.get_doc(doctype="User", email=email, first_name=name, send_welcome_email=0).insert(
			ignore_permissions=True
		)
		user.add_roles("Projects User")
		return email

	def _task(self, subject="Migrate the ledgers"):
		return quick_add_task(subject, self.project, assignees=self.people)

	def _assignees_of(self, task_name):
		return sorted(
			frappe.get_all(
				"ToDo",
				filters={"reference_type": "Task", "reference_name": task_name, "status": "Open"},
				pluck="allocated_to",
			)
		)

	def test_splitting_gives_each_person_a_part_and_clears_the_umbrella(self):
		card = self._task()

		parts = split_task(card["name"])

		self.assertEqual(len(parts), 3)
		self.assertEqual(
			sorted(part.assignees[0]["user"] for part in parts), sorted(self.people)
		)
		self.assertEqual([part.cycle_status for part in parts], ["Assigned"] * 3)
		# The umbrella belongs to nobody now; the parts carry the work.
		self.assertEqual(self._assignees_of(card["name"]), [])
		self.assertTrue(frappe.db.get_value("Task", card["name"], "is_group"))
		self.assertEqual(frappe.db.get_value("Task", parts[0].name, "project"), self.project)

	def test_a_part_starts_and_finishes_on_its_own(self):
		card = self._task()
		[first, *_] = split_task(card["name"])
		part = frappe.get_doc("Task", first.name)

		self.assertEqual([action["to_status"] for action in allowed_transitions(part)], ["In Progress"])
		apply_transition(part, "In Progress")
		part.reload()
		self.assertEqual([action["label"] for action in allowed_transitions(part)], ["My part is done"])

		apply_transition(part, "Closed")

		part.reload()
		self.assertEqual(part.cycle_status, "Closed")
		self.assertEqual(part.status, "Completed")

	def test_the_first_part_to_start_puts_the_whole_task_in_progress(self):
		card = self._task()
		[first, *_] = split_task(card["name"])

		apply_transition(frappe.get_doc("Task", first.name), "In Progress")

		self.assertEqual(frappe.db.get_value("Task", card["name"], "cycle_status"), "In Progress")

	def test_the_task_waits_for_every_part_before_review(self):
		card = self._task()
		parts = split_task(card["name"])
		for part in parts[:2]:
			doc = frappe.get_doc("Task", part.name)
			apply_transition(doc, "In Progress")
			doc.reload()
			apply_transition(doc, "Closed")

		umbrella = frappe.get_doc("Task", card["name"])
		self.assertRaises(frappe.ValidationError, apply_transition, umbrella, "Submitted for Review")

		last = frappe.get_doc("Task", parts[2].name)
		apply_transition(last, "In Progress")
		last.reload()
		apply_transition(last, "Closed")

		umbrella.reload()
		apply_transition(umbrella, "Submitted for Review")
		self.assertEqual(umbrella.cycle_status, "Submitted for Review")

	def test_a_part_is_never_reviewed_on_its_own(self):
		card = self._task()
		[first, *_] = split_task(card["name"])
		part = frappe.get_doc("Task", first.name)
		apply_transition(part, "In Progress")
		part.reload()
		apply_transition(part, "Closed")

		self.assertEqual(frappe.db.count("Task", {"ob_review_for": first.name}), 0)

	def test_clients_see_the_task_not_its_parts(self):
		card = self._task()
		split_task(card["name"])

		names = [row["name"] for row in get_client_board(self.customer)]

		self.assertIn(card["name"], names)
		self.assertEqual([name for name in names if frappe.db.get_value("Task", name, "parent_task")], [])

	def test_someone_can_join_later_and_an_untouched_part_can_go(self):
		card = self._task()
		split_task(card["name"], users=frappe.as_json(self.people[:2]))
		self.assertEqual(len(get_parts(card["name"])), 2)

		parts = add_part(card["name"], self.people[2])
		self.assertEqual(len(parts), 3)

		joined = next(part for part in parts if part.assignees[0]["user"] == self.people[2])
		self.assertEqual(len(remove_part(joined.name)), 2)

	def test_a_part_with_time_on_it_stays(self):
		card = self._task()
		[first, *_] = split_task(card["name"])
		create_block(f"{today()} 09:00:00", f"{today()} 10:00:00", task=first.name, user=self.people[0])

		self.assertRaises(frappe.ValidationError, remove_part, first.name)
		self.assertEqual(get_parts(card["name"])[0].booked_minutes, 60)
