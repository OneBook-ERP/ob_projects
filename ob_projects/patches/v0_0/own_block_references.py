import frappe


def execute():
	"""OB Time Entry's reference fields were Custom Fields added by ob_revops. They are
	now part of the doctype, and a Custom Field with the same name would show twice.
	Deleting the Custom Field leaves the column and its data in place."""
	for fieldname in ("reference_doctype", "reference_name"):
		frappe.db.delete("Custom Field", {"dt": "OB Time Entry", "fieldname": fieldname})
	frappe.clear_cache(doctype="OB Time Entry")
