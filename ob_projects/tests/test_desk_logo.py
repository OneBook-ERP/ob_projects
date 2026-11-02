import frappe
from frappe.tests import IntegrationTestCase

from ob_projects.setup_defaults import ensure_desk_logo


class TestDeskLogo(IntegrationTestCase):
	def _icon(self):
		name = frappe.db.get_value("Desktop Icon", {"app": "ob_projects", "icon_type": "App"})
		if name:
			return name
		return (
			frappe.get_doc(
				doctype="Desktop Icon",
				label="OB Projects",
				link_type="External",
				icon_type="App",
				app="ob_projects",
				link="/ob-projects",
			)
			.insert(ignore_permissions=True)
			.name
		)

	def test_a_new_logo_reaches_the_desk_icon_on_migrate(self):
		icon = self._icon()
		frappe.db.set_value("Desktop Icon", icon, "logo_url", "/assets/ob_projects/images/logo.svg")

		ensure_desk_logo()

		self.assertEqual(
			frappe.db.get_value("Desktop Icon", icon, "logo_url"),
			frappe.get_hooks("add_to_apps_screen", app_name="ob_projects")[0]["logo"],
		)
