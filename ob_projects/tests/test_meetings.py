from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, today
from frappe.utils.password import set_encrypted_password

from ob_projects.api import meetings
from ob_projects.api.blocks import create_block
from ob_projects.api.tasks import quick_add_task
from ob_projects.notifications import send_daily_digest
from ob_projects.tests.test_teams import _company

GOOGLE = "frappe.integrations.doctype.google_calendar.google_calendar.insert_event_in_google_calendar"
MEET = "https://meet.google.com/abc-defg-hij"


def _google_answers(doc, method=None):
	"""What Frappe's push does once Google replies: the link lands on the Event."""
	if doc.add_video_conferencing and doc.sync_with_google_calendar:
		doc.db_set("google_meet_link", MEET)


class TestMeetings(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		self.suffix = frappe.generate_hash(length=6)
		self.organiser = self._person("organiser")
		self.teammate = self._person("teammate")
		self.project = frappe.get_doc(doctype="Project", project_name=f"Call Project {self.suffix}").insert().name
		self.task = quick_add_task("Requirement walkthrough", self.project, assignee=self.organiser)["name"]
		settings = frappe.get_single("Google Settings")
		settings.update({"enable": 1, "client_id": "client.apps.googleusercontent.com", "client_secret": "secret"})
		settings.save()

	def tearDown(self):
		frappe.set_user("Administrator")

	def _person(self, prefix):
		email = f"meet-{prefix}-{self.suffix}@example.com"
		user = frappe.get_doc(doctype="User", email=email, first_name=prefix.title(), send_welcome_email=0).insert(
			ignore_permissions=True
		)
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

	def _connect(self, user):
		calendar = frappe.get_doc(
			doctype="Google Calendar",
			enable=1,
			user=user,
			calendar_name=f"Calls {self.suffix}",
			google_calendar_id="primary",
			push_to_google_calendar=1,
		).insert(ignore_permissions=True)
		set_encrypted_password("Google Calendar", calendar.name, "refresh-token", "refresh_token")

	def _call(self, day=None):
		day = day or today()
		frappe.set_user(self.organiser)
		block = create_block(f"{day} 11:00:00", f"{day} 11:30:00", task=self.task)
		return block["name"] if isinstance(block, dict) else block

	def _contact(self):
		return frappe.get_doc(
			doctype="Contact", first_name="Ravi", email_ids=[{"email_id": f"ravi-{self.suffix}@client.example", "is_primary": 1}]
		).insert(ignore_permissions=True).name

	def test_a_call_gets_a_meet_link_and_invites_the_people_on_it(self):
		self._connect(self.organiser)
		block = self._call()
		contact = self._contact()

		with patch(GOOGLE, side_effect=_google_answers):
			row = meetings.add_meet_link(block, people=[self.teammate, self.organiser], contacts=[contact])

		self.assertEqual(row["meet_link"], MEET)
		event = frappe.get_doc("Event", frappe.db.get_value("OB Time Entry", block, "meet_event"))
		self.assertTrue(event.add_video_conferencing and event.sync_with_google_calendar)
		# The organiser is the calendar's owner, not a guest.
		self.assertEqual(
			sorted(row.email for row in event.event_participants), sorted([self.teammate, f"ravi-{self.suffix}@client.example"])
		)

	def test_the_task_records_the_call(self):
		self._connect(self.organiser)
		block = self._call()

		with patch(GOOGLE, side_effect=_google_answers):
			meetings.add_meet_link(block)

		self.assertTrue(
			frappe.db.exists("Comment", {"reference_doctype": "Task", "reference_name": self.task, "content": ["like", f"%{MEET}%"]})
		)

	def test_no_link_without_a_connected_calendar(self):
		block = self._call()

		self.assertRaises(frappe.ValidationError, meetings.add_meet_link, block)

	def test_someone_else_cannot_put_a_call_on_my_block(self):
		self._connect(self.teammate)
		block = self._call()
		frappe.set_user(self.teammate)

		self.assertRaises(frappe.PermissionError, meetings.add_meet_link, block)

	def test_the_morning_digest_carries_todays_calls(self):
		self._connect(self.organiser)
		block = self._call()
		with patch(GOOGLE, side_effect=_google_answers):
			meetings.add_meet_link(block)
		frappe.set_user("Administrator")
		frappe.db.set_single_value("OB Projects Settings", "daily_digest", 1)
		frappe.clear_document_cache("OB Projects Settings", "OB Projects Settings")

		with patch("ob_projects.notifications.enqueue_create_notification") as notify:
			send_daily_digest()

		sent = {call.args[0][0]: call.args[1] for call in notify.call_args_list}
		self.assertIn(MEET, sent[self.organiser]["subject"])
		self.assertTrue(sent[self.organiser]["link"].endswith("/my-day"))

	def test_only_a_system_manager_sets_up_google(self):
		frappe.set_user(self.organiser)
		self.assertRaises(frappe.PermissionError, meetings.save_google_settings, "id", "secret")
		self.assertFalse(meetings.get_meet_status()["can_configure"])
		self.assertTrue(meetings.get_meet_status()["ready"])

	def test_the_clients_contacts_are_offered_as_guests(self):
		customer = frappe.get_doc(doctype="Customer", customer_name=f"Call Client {self.suffix}", customer_type="Company").insert().name
		frappe.db.set_value("Project", self.project, "customer", customer)
		contact = frappe.get_doc(
			doctype="Contact",
			first_name="Ravi",
			email_ids=[{"email_id": f"ravi-{self.suffix}@client.example", "is_primary": 1}],
			links=[{"link_doctype": "Customer", "link_name": customer}],
		).insert(ignore_permissions=True)
		frappe.get_doc(doctype="Contact", first_name="No Email", links=[{"link_doctype": "Customer", "link_name": customer}]).insert(
			ignore_permissions=True
		)

		self.assertEqual([row.name for row in meetings.get_invite_contacts(self.project)], [contact.name])
