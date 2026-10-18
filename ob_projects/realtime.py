"""Tell open OB Projects boards that something they show has changed.

Hooked from doc_events so edits made anywhere — the SPA, Desk, a background
job — reach every open board. Frappe only puts System Users in the site-wide
room, so client users don't receive these; the client shell refetches on
window focus instead.
"""

import frappe


def publish_task_change(task_name):
	frappe.publish_realtime("ob_task_updated", {"name": task_name}, after_commit=True)


def on_task_change(doc, method=None):
	publish_task_change(doc.name)


def on_todo_change(doc, method=None):
	if doc.reference_type == "Task" and doc.reference_name:
		publish_task_change(doc.reference_name)


def on_comment_change(doc, method=None):
	if doc.reference_doctype == "Task" and doc.reference_name:
		publish_task_change(doc.reference_name)


def on_file_change(doc, method=None):
	if doc.attached_to_doctype == "Task" and doc.attached_to_name:
		publish_task_change(doc.attached_to_name)


def on_block_change(doc, method=None):
	frappe.publish_realtime("ob_block_updated", {"name": doc.name, "user": doc.user}, after_commit=True)


def on_project_change(doc, method=None):
	frappe.publish_realtime("ob_project_updated", {"name": doc.name}, after_commit=True)
