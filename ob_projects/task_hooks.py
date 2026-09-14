import frappe


def sync_expected_time(doc, method=None):
	"""Keep ERPNext's own expected time in step with the task's size."""
	size = doc.get("task_size")
	if size and doc.has_value_changed("task_size"):
		minutes = frappe.db.get_value("Task Size", size, "minutes")
		if minutes:
			doc.expected_time = round(minutes / 60, 2)
