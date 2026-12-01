import frappe


def execute():
	"""Task types no longer carry their own GitHub switch: Development work opens issues."""
	frappe.delete_doc_if_exists("Custom Field", "Task Type-ob_github_issue")
