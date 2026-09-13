import frappe
from frappe.tests import IntegrationTestCase


class TestTaskChecklistItem(IntegrationTestCase):
	def test_row_shape(self):
		row = frappe.get_doc(
			doctype="Task Checklist Item",
			label="Confirm client sign-off",
			is_complete=0,
		)
		row.parenttype = "ToDo"
		row.parentfield = "checklist_items"
		self.assertEqual(row.label, "Confirm client sign-off")
		self.assertEqual(row.is_complete, 0)
