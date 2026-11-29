"""Google Meet links on calls planned in My Day.

Nothing here talks to Google directly. A meeting is a Frappe Event marked for
video conferencing and pushed to the organiser's Google Calendar by Frappe's own
integration, which asks Google for a Meet link, sends the invites, and keeps the
link on the Event. The block, the task's activity and the morning digest then
carry that link.

It needs, once, a Google OAuth client in Settings (Google gives no way round
pasting its id and secret), and, per person, their calendar connected.
"""

import frappe
from frappe import _
from frappe.utils import get_datetime, get_url

from ob_projects.api.access import assert_internal, is_system_manager
from ob_projects.api.blocks import _block, _writable_block

CALLBACK = "frappe.integrations.doctype.google_calendar.google_calendar.google_callback"


@frappe.whitelist()
def get_meet_status():
	assert_internal()
	settings = frappe.get_single("Google Settings")
	ready = bool(settings.enable and settings.client_id and settings.get_password("client_secret", raise_exception=False))
	calendar = _my_calendar()
	return {
		"ready": ready,
		"can_configure": is_system_manager(),
		"client_id": settings.client_id if is_system_manager() else None,
		# Google only sends people back to an address registered on the OAuth client.
		"redirect_uri": f"{get_url()}?cmd={CALLBACK}",
		"connected": bool(calendar and calendar.refresh_token_set),
		"calendar": calendar and calendar.name,
	}


@frappe.whitelist(methods=["POST"])
def save_google_settings(client_id, client_secret=None):
	assert_internal()
	if not is_system_manager():
		frappe.throw(_("Only a System Manager sets up Google."), frappe.PermissionError)
	settings = frappe.get_single("Google Settings")
	settings.enable = 1
	settings.client_id = (client_id or "").strip()
	if client_secret:
		settings.client_secret = client_secret.strip()
	settings.save(ignore_permissions=True)
	return get_meet_status()


@frappe.whitelist(methods=["POST"])
def connect_my_calendar():
	"""The Google consent page for this person's own calendar."""
	from frappe.integrations.doctype.google_calendar.google_calendar import authorize_access

	assert_internal()
	if not get_meet_status()["ready"]:
		frappe.throw(_("Google isn't set up yet. A System Manager adds it in Settings."))
	name = frappe.db.get_value("Google Calendar", {"user": frappe.session.user})
	if not name:
		calendar = frappe.get_doc(
			{
				"doctype": "Google Calendar",
				"enable": 1,
				"user": frappe.session.user,
				"calendar_name": f"OB Projects – {frappe.session.user}",
				# Their own calendar, so invites come from them; Frappe would otherwise make a new one.
				"google_calendar_id": "primary",
				"push_to_google_calendar": 1,
				"pull_from_google_calendar": 0,
			}
		).insert(ignore_permissions=True)
		name = calendar.name
	return {"url": authorize_access(name, reauthorize=True)}


@frappe.whitelist(methods=["POST"])
def add_meet_link(block, people=None, contacts=None):
	"""Make this block a Google Meet call, inviting teammates and client contacts."""
	assert_internal()
	entry = _writable_block(block)
	calendar = _my_calendar()
	if not calendar or not calendar.refresh_token_set:
		frappe.throw(_("Connect your Google Calendar first, from Settings."))
	if entry.meet_event:
		frappe.throw(_("This block already has a meeting."))

	people = frappe.parse_json(people) if isinstance(people, str) else people or []
	contacts = frappe.parse_json(contacts) if isinstance(contacts, str) else contacts or []
	subject = entry.title or (entry.task and frappe.db.get_value("Task", entry.task, "subject")) or _("Call")
	event = frappe.get_doc(
		{
			"doctype": "Event",
			"subject": subject,
			"event_type": "Private",
			"starts_on": get_datetime(entry.from_time),
			"ends_on": get_datetime(entry.to_time),
			"description": _meeting_note(entry),
			"add_video_conferencing": 1,
			"sync_with_google_calendar": 1,
			"google_calendar": calendar.name,
			"event_participants": _participants(people, contacts),
		}
	)
	# Frappe's own hook pushes it to Google here and writes the Meet link back.
	event.insert()
	link = frappe.db.get_value("Event", event.name, "google_meet_link")
	if not link:
		frappe.throw(_("Google didn't return a Meet link. Check the calendar connection in Settings."))

	frappe.db.set_value("OB Time Entry", entry.name, {"meet_link": link, "meet_event": event.name})
	if entry.task:
		_note_on_task(entry, link)
	return _block(entry.name)


def meetings_today(users, day):
	"""{user: [blocks with a Meet link today]}, for the morning digest."""
	rows = frappe.get_all(
		"OB Time Entry",
		filters={"user": ["in", users], "entry_date": day, "meet_link": ["is", "set"]},
		fields=["user", "title", "from_time", "meet_link"],
		order_by="from_time asc",
	)
	found = {}
	for row in rows:
		found.setdefault(row.user, []).append(row)
	return found


def _my_calendar():
	name = frappe.db.get_value("Google Calendar", {"user": frappe.session.user, "enable": 1})
	if not name:
		return None
	calendar = frappe.get_doc("Google Calendar", name)
	calendar.refresh_token_set = bool(calendar.get_password("refresh_token", raise_exception=False))
	return calendar


def _participants(people, contacts):
	rows = []
	for user in people:
		if user and user != frappe.session.user:
			rows.append({"reference_doctype": "User", "reference_docname": user, "email": user})
	for contact in contacts:
		email = frappe.db.get_value("Contact", contact, "email_id")
		if email:
			rows.append({"reference_doctype": "Contact", "reference_docname": contact, "email": email})
	return rows


def _meeting_note(entry):
	if not entry.task:
		return None
	return _("About {0}: {1}").format(entry.task, get_url(f"/ob-projects/?task={entry.task}"))


def _note_on_task(entry, link):
	when = frappe.format(get_datetime(entry.from_time), {"fieldtype": "Datetime"})
	frappe.get_doc(
		{
			"doctype": "Comment",
			"comment_type": "Info",
			"reference_doctype": "Task",
			"reference_name": entry.task,
			"content": _('Google Meet call on {0}: <a href="{1}">{1}</a>').format(when, link),
		}
	).insert(ignore_permissions=True)


@frappe.whitelist()
def get_invite_contacts(project=None):
	"""The client's contacts with an email, to invite to a call about their project."""
	assert_internal()
	customer = project and frappe.db.get_value("Project", project, "customer")
	if not customer:
		return []
	names = frappe.get_all(
		"Dynamic Link",
		filters={"parenttype": "Contact", "link_doctype": "Customer", "link_name": customer},
		pluck="parent",
	)
	return frappe.get_all(
		"Contact",
		filters={"name": ["in", names or [""]], "email_id": ["is", "set"]},
		fields=["name", "full_name", "email_id"],
		order_by="full_name asc",
	)
