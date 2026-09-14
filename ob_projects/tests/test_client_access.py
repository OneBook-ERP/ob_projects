import frappe
from frappe.tests import IntegrationTestCase

from ob_projects.api.access import customer_for_user
from ob_projects.api.client_access import (
	client_home_page,
	get_client_access,
	get_client_setup_link,
	grant_client_access,
	invite_client_contact,
)
from ob_projects.api.projects import create_client


class TestClientAccess(IntegrationTestCase):
	def _customer(self):
		return frappe.get_doc(
			doctype="Customer", customer_name=f"Access Client {frappe.generate_hash(length=6)}", customer_type="Company"
		).insert().name

	def _email(self, prefix="client"):
		return f"{prefix}-{frappe.generate_hash(length=6)}@example.com"

	def _team_member(self, roles):
		email = self._email("member")
		user = frappe.get_doc(doctype="User", email=email, first_name="Member", send_welcome_email=0).insert(ignore_permissions=True)
		user.add_roles(*roles)
		if not frappe.db.exists("Gender", "Other"):
			frappe.get_doc(doctype="Gender", gender="Other").insert(ignore_permissions=True)
		frappe.get_doc(
			doctype="Employee", first_name="Member", gender="Other", date_of_birth="1990-01-01",
			date_of_joining="2024-01-01", company=frappe.get_all("Company", pluck="name", limit=1)[0],
			status="Active", user_id=email, create_user_permission=0,
		).insert(ignore_permissions=True)
		return email

	def test_invite_creates_linked_contact_and_portal_login(self):
		customer = self._customer()
		email = self._email()

		result = invite_client_contact(customer, email, "Priya Nair")

		self.assertEqual(customer_for_user(email), customer)
		self.assertEqual(frappe.db.get_value("User", email, "user_type"), "Website User")
		self.assertFalse(result["email_sent"])  # no outgoing email account on the test site
		[row] = get_client_access(customer)["contacts"]
		self.assertEqual((row["full_name"], row["status"]), ("Priya Nair", "invited"))

	def test_invite_reuses_existing_contact_and_is_repeatable(self):
		customer = self._customer()
		email = self._email()
		# A contact without a login, as the New Client dialog creates when invite is off.
		grant_client_access(customer, email, "No Login Yet", create_login=False)
		self.assertEqual(get_client_access(customer)["contacts"][0]["status"], "no_login")

		invite_client_contact(customer, email)
		invite_client_contact(customer, email)

		self.assertEqual(len(get_client_access(customer)["contacts"]), 1)
		self.assertEqual(get_client_access(customer)["contacts"][0]["status"], "invited")

	def test_refuses_team_member_email_and_other_clients_contacts(self):
		customer, other = self._customer(), self._customer()
		member = self._team_member(["Projects User"])
		self.assertRaises(frappe.ValidationError, invite_client_contact, customer, member)

		email = self._email()
		invite_client_contact(other, email)
		self.assertRaises(frappe.ValidationError, invite_client_contact, customer, email)

	def test_muted_email_is_reported_as_not_sent(self):
		customer = self._customer()
		frappe.flags.mute_emails = True
		try:
			result = invite_client_contact(customer, self._email())
			self.assertFalse(result["email_sent"])
			self.assertFalse(get_client_access(customer)["email_ready"])
		finally:
			frappe.flags.mute_emails = False

	def test_invalid_email_raises(self):
		self.assertRaises(frappe.ValidationError, invite_client_contact, self._customer(), "not-an-email")

	def test_setup_link_is_system_manager_only(self):
		customer = self._customer()
		email = self._email()
		invite_client_contact(customer, email)

		link = get_client_setup_link(customer, email)["link"]
		self.assertIn("/update-password?key=", link)
		self.assertRaises(frappe.ValidationError, get_client_setup_link, self._customer(), email)

		member = self._team_member(["Projects User", "Sales User"])
		original_user = frappe.session.user
		try:
			frappe.set_user(member)
			self.assertEqual(get_client_access(customer)["can_share_links"], False)
			self.assertRaises(frappe.PermissionError, get_client_setup_link, customer, email)
			invite_client_contact(customer, self._email())  # team members can still invite
		finally:
			frappe.set_user(original_user)

	def test_client_users_land_in_the_app(self):
		customer = self._customer()
		email = self._email()
		invite_client_contact(customer, email)

		self.assertEqual(client_home_page(email), "ob-projects")
		self.assertIsNone(client_home_page("Administrator"))

	def test_create_client_with_invite_uses_the_same_flow(self):
		email = self._email()

		client = create_client(f"Invite Client {frappe.generate_hash(length=6)}", contact_name="Sam", contact_email=email, invite=True)

		self.assertEqual(client["access"]["user"], email)
		self.assertEqual(customer_for_user(email), client["name"])

	def test_outsider_cannot_manage_access(self):
		customer = self._customer()
		outsider = frappe.get_doc(
			doctype="User", email=self._email("outsider"), first_name="Out", user_type="Website User", send_welcome_email=0
		).insert(ignore_permissions=True)
		original_user = frappe.session.user
		try:
			frappe.set_user(outsider.name)
			self.assertRaises(frappe.PermissionError, get_client_access, customer)
			self.assertRaises(frappe.PermissionError, invite_client_contact, customer, self._email())
		finally:
			frappe.set_user(original_user)
