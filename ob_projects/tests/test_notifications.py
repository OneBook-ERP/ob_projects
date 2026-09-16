import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, today

from ob_projects.api.client_access import grant_client_access
from ob_projects.api.lifecycle import transition_task
from ob_projects.api.notifications import (
	get_notification_settings,
	get_notifications,
	mark_all_notifications_read,
	mark_notifications_read,
	set_notification_settings,
)
from ob_projects.api.tasks import add_comment, quick_add_task
from ob_projects.api.uat import respond_to_uat
from ob_projects.notifications import NOTIFICATION_TYPE, ensure_notification_type, send_daily_digest


class TestNotifications(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		ensure_notification_type()

	def setUp(self):
		frappe.set_user("Administrator")
		self.owner = self._user("owner")
		self.assignee = self._user("builder")
		customer = frappe.get_doc(
			doctype="Customer", customer_name=f"Notify Client {frappe.generate_hash(length=6)}", customer_type="Company"
		).insert()
		self.customer = customer.name
		self.project = frappe.get_doc(
			doctype="Project",
			project_name=f"Notify Project {frappe.generate_hash(length=6)}",
			customer=customer.name,
			project_owner=self.owner,
		).insert().name
		self.task = quick_add_task("Tax invoice <b>format</b>", self.project, assignee=self.assignee)["name"]

	def tearDown(self):
		frappe.set_user("Administrator")

	def _user(self, prefix):
		email = f"notify-{prefix}-{frappe.generate_hash(length=6)}@example.com"
		user = frappe.get_doc(doctype="User", email=email, first_name=prefix.title(), send_welcome_email=0).insert(ignore_permissions=True)
		user.add_roles("Projects User")
		return email

	def _logs(self, user):
		return frappe.get_all(
			"Notification Log",
			filters={"for_user": user, "type": NOTIFICATION_TYPE, "document_name": self.task},
			fields=["subject", "email_content", "link", "from_user"],
			order_by="creation asc",
		)

	def _as(self, user, fn, *args):
		frappe.set_user(user)
		try:
			return fn(*args)
		finally:
			frappe.set_user("Administrator")

	def _submit(self):
		self._as(self.assignee, transition_task, self.task, "In Progress")
		self._as(self.assignee, transition_task, self.task, "Submitted for Review")

	def test_submission_notifies_owner_but_not_the_submitter(self):
		self._submit()

		[log] = self._logs(self.owner)
		self.assertIn("submitted", log.subject)
		self.assertIn("&lt;b&gt;format&lt;/b&gt;", log.subject)  # task titles are escaped
		self.assertIn(f"/ob-projects/?task={self.task}", log.link)
		self.assertEqual(log.from_user, self.assignee)
		self.assertEqual(self._logs(self.assignee), [])

	def test_send_back_notifies_assignee_with_reason(self):
		self._submit()
		self._as(self.owner, transition_task, self.task, "Owner Rejected", "Totals are off")

		[log] = self._logs(self.assignee)
		self.assertIn("sent back", log.subject)
		self.assertIn("Totals are off", log.email_content)

	def test_uat_notifies_assignee_and_client_users(self):
		client = f"notify-client-{frappe.generate_hash(length=6)}@example.com"
		grant_client_access(self.customer, client, "Client Person")
		self._submit()
		self._as(self.owner, transition_task, self.task, "UAT Queued")

		self.assertIn("sent it to", self._logs(self.assignee)[0].subject)
		[client_log] = self._logs(client)
		self.assertIn("ready for your review", client_log.subject)
		self.assertIn("/ob-projects/uat?task=", client_log.link)

	def test_client_decision_notifies_assignee_and_owner(self):
		self._submit()
		self._as(self.owner, transition_task, self.task, "UAT Queued")
		entry = frappe.db.get_value("Client UAT Queue", {"task": self.task, "client_decision": "Pending"})
		respond_to_uat(entry, "Rejected", "Wrong layout")

		self.assertIn("requested changes", self._logs(self.owner)[-1].subject)
		self.assertIn("Wrong layout", self._logs(self.assignee)[-1].email_content)

	def test_comment_notifies_participants_except_author(self):
		add_comment(self.task, "<p>First cut ready</p>")  # as Administrator, not a participant

		self.assertIn("commented", self._logs(self.owner)[0].subject)
		self.assertIn("First cut ready", self._logs(self.assignee)[0].email_content)
		self.assertEqual(frappe.db.count("Notification Log", {"for_user": "Administrator", "document_name": self.task, "type": NOTIFICATION_TYPE}), 0)

	def test_people_who_turned_notifications_off_are_skipped(self):
		self._as(self.owner, set_notification_settings, False, False)
		self._submit()
		self.assertEqual(self._logs(self.owner), [])

	def test_inbox_returns_plain_text_and_marks_read(self):
		self._submit()
		frappe.set_user(self.owner)
		inbox = get_notifications()
		item = next(row for row in inbox["items"] if row["task"] == self.task)
		# Frappe's <strong> markup is gone; the title's own characters survive as typed.
		self.assertEqual(item["text"], "Builder submitted Tax invoice <b>format</b> for your review")
		self.assertEqual(item["url"], f"/ob-projects/?task={self.task}")
		self.assertGreaterEqual(inbox["unread"], 1)

		mark_notifications_read([item["name"]])
		self.assertTrue(next(row for row in get_notifications()["items"] if row["name"] == item["name"])["read"])
		self.assertEqual(mark_all_notifications_read()["unread"], 0)

	def test_inbox_leaves_unrelated_desk_notifications_out(self):
		self._submit()
		frappe.get_doc(
			doctype="Notification Log",
			for_user=self.owner,
			type="Alert",
			document_type="Sales Invoice",
			document_name="SINV-TEST-0001",
			subject="An invoice needs your attention",
		).insert(ignore_permissions=True)

		frappe.set_user(self.owner)
		inbox = get_notifications()

		self.assertNotIn("Sales Invoice", [row["type"] for row in inbox["items"]])
		self.assertTrue(all(row["text"] != "An invoice needs your attention" for row in inbox["items"]))
		# The badge counts the same entries the panel shows, and clearing leaves the rest alone.
		self.assertEqual(inbox["unread"], len([row for row in inbox["items"] if not row["read"]]))
		mark_all_notifications_read()
		self.assertFalse(
			frappe.db.get_value(
				"Notification Log", {"for_user": self.owner, "document_type": "Sales Invoice"}, "read"
			)
		)

	def test_email_switch_only_toggles_this_apps_type(self):
		frappe.set_user(self.owner)
		settings = set_notification_settings(True, True)
		self.assertTrue(settings["email_enabled"])
		settings = set_notification_settings(True, False)
		self.assertFalse(settings["email_enabled"])
		self.assertTrue(get_notification_settings()["enabled"])

	def test_daily_digest_counts_due_and_overdue(self):
		quick_add_task("Due today", self.project, assignee=self.assignee, exp_end_date=today())
		quick_add_task("Late", self.project, assignee=self.assignee, exp_end_date=add_days(today(), -3))

		send_daily_digest()

		[digest] = frappe.get_all(
			"Notification Log",
			filters={"for_user": self.assignee, "type": NOTIFICATION_TYPE, "document_name": ["is", "not set"]},
			fields=["subject", "link"],
		)
		self.assertIn("<strong>1</strong> due today", digest.subject)
		self.assertIn("<strong>1</strong> overdue", digest.subject)
		self.assertIn("/ob-projects/my-tasks", digest.link)
