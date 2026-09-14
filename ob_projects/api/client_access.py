"""Who at a client can log in to see their tasks and sign off UAT.

A client user is a Website User whose email sits on a Contact linked to the
Customer (see access.customer_for_user). Invites work whether or not the site
can send email: the login is always created, and the invite is emailed only
when an outgoing email account exists.
"""

import frappe
from frappe import _, are_emails_muted
from frappe.email.doctype.email_account.email_account import EmailAccount
from frappe.utils import validate_email_address

from ob_projects.api.access import assert_internal, customer_for_user, is_system_manager

CONTACT_STATUSES = ("active", "invited", "no_login", "disabled", "team_member", "no_email")


@frappe.whitelist()
def get_client_access(customer):
	assert_internal()
	if not frappe.has_permission("Customer", "read", customer):
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	return {
		"contacts": _contacts_for(customer),
		"email_ready": _email_ready(),
		"can_share_links": is_system_manager(),
	}


@frappe.whitelist(methods=["POST"])
def invite_client_contact(customer, email, full_name=None):
	"""Give someone at the client a login. Safe to repeat: re-sends the invite."""
	assert_internal()
	if not frappe.has_permission("Customer", "write", customer):
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	return grant_client_access(customer, email, full_name, create_login=True)


@frappe.whitelist()
def get_client_setup_link(customer, email):
	"""A one-time set-password link to hand over when the site can't email it.

	System Managers only: whoever holds this link can sign in as the client and
	approve UAT in their name, so it must not be available to every team member.
	"""
	assert_internal()
	if not is_system_manager():
		frappe.throw(_("Only a System Manager can create set-password links."), frappe.PermissionError)
	if customer_for_user(email) != customer:
		frappe.throw(_("{0} isn't a contact for this client.").format(email))
	user_type = frappe.db.get_value("User", email, "user_type")
	if user_type != "Website User":
		frappe.throw(_("Invite {0} before creating a set-password link.").format(email))
	return {"link": frappe.get_doc("User", email)._reset_password(send_email=False)}


def grant_client_access(customer, email, full_name=None, create_login=True):
	email = validate_email_address((email or "").strip(), throw=True).lower()
	user_type = frappe.db.get_value("User", email, "user_type")
	if user_type and user_type != "Website User":
		frappe.throw(_("{0} belongs to a team member account. Use the client's own email address.").format(email))
	linked_to = customer_for_user(email)
	if linked_to and linked_to != customer:
		frappe.throw(_("{0} is already a contact for {1}.").format(email, linked_to))

	contact = _ensure_contact(customer, email, full_name)
	if not create_login:
		return {"contact": contact, "user": None, "email_sent": False}

	user = _ensure_portal_user(email, full_name)
	return {"contact": contact, "user": user.name, "email_sent": _send_invite(user)}


def client_home_page(user):
	"""Hooked as get_website_user_home_page: client users land in the app, not the generic portal."""
	return "ob-projects" if customer_for_user(user) else None


def _contacts_for(customer):
	names = frappe.get_all(
		"Dynamic Link",
		filters={"parenttype": "Contact", "link_doctype": "Customer", "link_name": customer},
		pluck="parent",
	)
	if not names:
		return []
	contacts = frappe.get_all(
		"Contact", filters={"name": ["in", names]}, fields=["name", "first_name", "last_name"], order_by="creation asc"
	)
	primary_email = {}
	for row in frappe.get_all(
		"Contact Email",
		filters={"parenttype": "Contact", "parent": ["in", names]},
		fields=["parent", "email_id"],
		order_by="is_primary desc, idx asc",
	):
		primary_email.setdefault(row.parent, row.email_id)
	users = {
		row.name: row
		for row in frappe.get_all(
			"User",
			filters={"name": ["in", list(primary_email.values()) or [""]]},
			fields=["name", "enabled", "user_type", "last_login"],
		)
	}
	return [
		{
			"contact": contact.name,
			"full_name": " ".join(filter(None, [contact.first_name, contact.last_name])) or primary_email.get(contact.name),
			"email": primary_email.get(contact.name),
			"status": _status(primary_email.get(contact.name), users.get(primary_email.get(contact.name))),
		}
		for contact in contacts
	]


def _status(email, user):
	if not email:
		return "no_email"
	if not user:
		return "no_login"
	if user.user_type != "Website User":
		return "team_member"
	if not user.enabled:
		return "disabled"
	return "active" if user.last_login else "invited"


def _ensure_contact(customer, email, full_name):
	for name in frappe.get_all("Contact Email", filters={"parenttype": "Contact", "email_id": email}, pluck="parent"):
		contact = frappe.get_doc("Contact", name)
		customers = [link.link_name for link in contact.links if link.link_doctype == "Customer"]
		if customer in customers:
			return contact.name
		if not customers:
			contact.append("links", {"link_doctype": "Customer", "link_name": customer})
			contact.save(ignore_permissions=True)
			return contact.name

	first_name, last_name = _split_name(full_name, email)
	contact = frappe.get_doc(doctype="Contact", first_name=first_name, last_name=last_name)
	contact.append("email_ids", {"email_id": email, "is_primary": 1})
	contact.append("links", {"link_doctype": "Customer", "link_name": customer})
	contact.insert(ignore_permissions=True)
	return contact.name


def _ensure_portal_user(email, full_name):
	if frappe.db.exists("User", email):
		user = frappe.get_doc("User", email)
		if not user.enabled:
			user.enabled = 1
			user.save(ignore_permissions=True)
		return user
	first_name, last_name = _split_name(full_name, email)
	user = frappe.get_doc(
		doctype="User",
		email=email,
		first_name=first_name,
		last_name=last_name,
		user_type="Website User",
		send_welcome_email=0,
	)
	user.insert(ignore_permissions=True)
	return user


def _send_invite(user):
	if not _email_ready():
		return False
	try:
		if user.last_login:
			user._reset_password(send_email=True)
		else:
			user.send_welcome_mail_to_user()
		return True
	except frappe.OutgoingEmailError:
		frappe.clear_messages()
		frappe.log_error(title="OB Projects client invite could not be emailed")
		return False


def _email_ready():
	# With emails muted Frappe hands back a placeholder account that never
	# sends, so muted counts as not ready rather than "invite emailed".
	return not are_emails_muted() and bool(EmailAccount.find_outgoing())


def _split_name(full_name, email):
	first, _sep, last = (full_name or "").strip().partition(" ")
	return first or email.split("@")[0], last or None
