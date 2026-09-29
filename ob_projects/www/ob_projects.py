import frappe
from frappe.website.utils import get_boot_data


def get_context(context):
	if frappe.session.user == "Guest":
		frappe.local.flags.redirect_location = "/login?redirect-to=/ob-projects"
		raise frappe.Redirect

	context.no_cache = 1
	context.boot = get_boot_data()
	context.boot["csrf_token"] = frappe.sessions.get_csrf_token()
	# The SPA opens its own socket.io connection for live board updates.
	context.boot["socketio_port"] = frappe.conf.socketio_port
	context.boot["site_name"] = frappe.local.site
	context.boot["posthog_api_key"] = frappe.conf.get("posthog_api_key")
	context.boot["posthog_host"] = frappe.conf.get("posthog_host")
