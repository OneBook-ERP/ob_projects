import uuid

import frappe
from frappe.tests import IntegrationTestCase

from ob_projects.api.views import delete_view, get_saved_views, save_view

STATE = {"filters": {"project": "PROJ-0001", "hide_done": True}, "view": "board", "groupBy": "status"}


class TestSavedViews(IntegrationTestCase):
	def setUp(self):
		self.suffix = str(uuid.uuid4())[:8]
		self.other = frappe.get_doc(
			doctype="User",
			email=f"views-{self.suffix}@example.com",
			first_name="View Tester",
			send_welcome_email=0,
		).insert(ignore_permissions=True)
		frappe.get_doc(
			doctype="Employee",
			first_name="View Tester",
			user_id=self.other.name,
			company=_company(),
			date_of_joining="2020-01-01",
			date_of_birth="1990-01-01",
			gender="Other",
			status="Active",
		).insert(ignore_permissions=True)

	def test_saving_a_view_returns_it_with_its_state(self):
		save_view(label=f"Mine {self.suffix}", route="/my-tasks", state=frappe.as_json(STATE))

		view = _find(get_saved_views(), f"Mine {self.suffix}")
		self.assertEqual(view["route"], "/my-tasks")
		self.assertEqual(view["state"]["filters"]["project"], "PROJ-0001")
		self.assertTrue(view["is_mine"])
		self.assertFalse(view["is_public"])

	def test_a_private_view_stays_out_of_someone_elses_sidebar(self):
		save_view(label=f"Private {self.suffix}", route="/my-tasks", state=frappe.as_json(STATE))

		frappe.set_user(self.other.name)
		try:
			self.assertIsNone(_find(get_saved_views(), f"Private {self.suffix}"))
		finally:
			frappe.set_user("Administrator")

	def test_a_shared_view_reaches_the_whole_team(self):
		save_view(label=f"Shared {self.suffix}", route="/clients", state=frappe.as_json(STATE), is_public=True)

		frappe.set_user(self.other.name)
		try:
			view = _find(get_saved_views(), f"Shared {self.suffix}")
			self.assertIsNotNone(view)
			self.assertFalse(view["is_mine"])
		finally:
			frappe.set_user("Administrator")

	def test_sharing_needs_manage_rights(self):
		frappe.set_user(self.other.name)
		try:
			self.assertRaises(
				frappe.PermissionError,
				save_view,
				label=f"Not allowed {self.suffix}",
				route="/my-tasks",
				state=frappe.as_json(STATE),
				is_public=True,
			)
		finally:
			frappe.set_user("Administrator")

	def test_someone_elses_view_cannot_be_deleted(self):
		result = save_view(label=f"Owned {self.suffix}", route="/my-tasks", state=frappe.as_json(STATE))
		name = _find(result, f"Owned {self.suffix}")["name"]

		frappe.set_user(self.other.name)
		try:
			self.assertRaises(frappe.PermissionError, delete_view, name)
		finally:
			frappe.set_user("Administrator")

	def test_deleting_a_view_removes_it(self):
		result = save_view(label=f"Temporary {self.suffix}", route="/my-tasks", state=frappe.as_json(STATE))
		name = _find(result, f"Temporary {self.suffix}")["name"]

		delete_view(name)

		self.assertIsNone(_find(get_saved_views(), f"Temporary {self.suffix}"))


def _find(result, label):
	return next((view for view in result["views"] if view["label"] == label), None)


def _company():
	if not frappe.db.exists("Company", "_Test Company"):
		frappe.get_doc(
			doctype="Company", company_name="_Test Company", abbr="TC", default_currency="USD"
		).insert(ignore_permissions=True)
	return "_Test Company"
