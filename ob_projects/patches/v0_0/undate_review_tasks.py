import frappe


def execute():
	"""Review tasks used to copy their original's due date, so every review of
	late work arrived already overdue. Open ones lose it."""
	frappe.db.set_value(
		"Task",
		{"ob_review_for": ["is", "set"], "cycle_status": ["!=", "Closed"], "exp_end_date": ["is", "set"]},
		"exp_end_date",
		None,
		update_modified=False,
	)
