import html
from urllib.parse import urlparse

import frappe
from frappe.desk.doctype.notification_settings.notification_settings import (
	create_notification_settings,
	is_email_notifications_enabled_for_type,
	is_notifications_enabled,
)
from frappe.utils import strip_html

from ob_projects.api.access import is_internal
from ob_projects.api.cards import users_info
from ob_projects.api.client_access import _email_ready
from ob_projects.notifications import APP_PATH, NOTIFICATION_TYPE

# The bell is this app's inbox, not a mirror of Desk's. Only work that lives in
# OB Projects counts: its own notifications, plus Frappe's own assignment and
# mention alerts on the documents this app is about.
APP_DOCTYPES = ["Task", "Project"]
APP_SCOPE = [["type", "=", NOTIFICATION_TYPE], ["document_type", "in", APP_DOCTYPES]]


@frappe.whitelist()
def get_notifications(limit=50):
	user = frappe.session.user
	logs = frappe.get_all(
		"Notification Log",
		filters={"for_user": user},
		or_filters=APP_SCOPE,
		fields=["name", "type", "subject", "title", "email_content", "document_type", "document_name", "from_user", "read", "link", "creation"],
		order_by="creation desc",
		limit=min(int(limit), 100),
	)
	people = users_info({log.from_user for log in logs})
	internal = is_internal()
	return {
		"items": [
			{
				"name": log.name,
				"type": log.type,
				# Frappe builds some subjects with raw document titles inside HTML, so the
				# app only ever receives plain text.
				"text": _plain(log.title or log.subject),
				"detail": _plain(log.email_content) if log.type == NOTIFICATION_TYPE else None,
				"task": log.document_name if log.document_type == "Task" else None,
				"url": _url(log, internal),
				"from_user": people.get(log.from_user),
				"read": log.read,
				"creation": log.creation,
			}
			for log in logs
		],
		"unread": _unread(user),
	}


@frappe.whitelist(methods=["POST"])
def mark_notifications_read(names):
	names = frappe.parse_json(names) or []
	user = frappe.session.user
	if names:
		frappe.db.set_value(
			"Notification Log",
			{"name": ["in", names], "for_user": user, "read": 0},
			"read",
			1,
			update_modified=False,
		)
	return {"unread": _unread(user)}


@frappe.whitelist(methods=["POST"])
def mark_all_notifications_read():
	"""Clears this app's unread entries; anything else in Desk's bell is left alone."""
	names = frappe.get_all(
		"Notification Log",
		filters={"for_user": frappe.session.user, "read": 0},
		or_filters=APP_SCOPE,
		pluck="name",
		limit=2000,
	)
	if names:
		frappe.db.set_value("Notification Log", {"name": ["in", names]}, "read", 1, update_modified=False)
	return {"unread": _unread(frappe.session.user)}


@frappe.whitelist()
def get_notification_settings():
	user = frappe.session.user
	return {
		"enabled": bool(is_notifications_enabled(user)),
		"email_enabled": bool(is_email_notifications_enabled_for_type(user, NOTIFICATION_TYPE)),
		"email_ready": _email_ready(),
	}


@frappe.whitelist(methods=["POST"])
def set_notification_settings(enabled, email_enabled):
	user = frappe.session.user
	create_notification_settings(user)
	settings = frappe.get_doc("Notification Settings", user)
	settings.enabled = 1 if frappe.parse_json(enabled) else 0

	# Only this app's email type is switched here; other Frappe notification emails keep
	# whatever the person chose in Desk.
	rows = [row for row in settings.email_notification_types if row.notification_type != NOTIFICATION_TYPE]
	settings.set("email_notification_types", rows)
	if frappe.parse_json(email_enabled):
		settings.enable_email_notifications = 1
		settings.append("email_notification_types", {"notification_type": NOTIFICATION_TYPE})
	settings.save(ignore_permissions=True)
	return get_notification_settings()


def _unread(user):
	return len(
		frappe.get_all(
			"Notification Log",
			filters={"for_user": user, "read": 0},
			or_filters=APP_SCOPE,
			pluck="name",
			limit=1000,
		)
	)


def _plain(value):
	return " ".join(html.unescape(strip_html(value or "")).split())


def _url(log, internal):
	if log.link:
		parsed = urlparse(log.link)
		if parsed.path.startswith(APP_PATH):
			return f"{parsed.path}?{parsed.query}" if parsed.query else parsed.path
		return log.link
	if internal and log.document_type and log.document_name:
		return f"/app/{frappe.scrub(log.document_type).replace('_', '-')}/{log.document_name}"
	return None
