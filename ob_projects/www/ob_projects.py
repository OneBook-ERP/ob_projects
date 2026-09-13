import frappe
from frappe.website.utils import get_boot_data


def get_context(context):
	context.no_cache = 1
	context.boot = get_boot_data()
	context.boot["csrf_token"] = frappe.sessions.get_csrf_token()
