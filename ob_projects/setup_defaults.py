"""Records the app needs on every site, created on install and migrate."""

import frappe

DEFAULT_TASK_TYPES = ["Bug", "Print Format", "Report", "Workflow Customization", "Integration", "New Feature", "Training"]
DEFAULT_TASK_SIZES = [("XS", "15 min", 15), ("S", "30 min", 30), ("M", "1 hour", 60), ("L", "2 hours", 120), ("XL", "4+ hours", 240)]


def ensure_task_types():
	"""Task types are ERPNext Task Type records. Seed defaults on a site with none,
	and make sure every type already on a task exists so the link never orphans data."""
	existing = set(frappe.get_all("Task Type", pluck="name"))
	wanted = set() if existing else set(DEFAULT_TASK_TYPES)
	if frappe.db.has_column("Task", "task_type"):
		wanted |= set(frappe.db.sql_list("select distinct task_type from `tabTask` where ifnull(task_type, '') != ''"))
	for name in sorted(wanted - existing):
		task_type = frappe.new_doc("Task Type")
		task_type.set("__newname", name)
		task_type.insert(ignore_permissions=True)


def convert_task_type_to_link():
	"""task_type started as a Select. Frappe refuses Select → Link through a Custom
	Field update, but both are the same varchar column, so switch the field
	definition directly. Runs before create_custom_fields; a no-op once converted."""
	name = frappe.db.get_value("Custom Field", {"dt": "Task", "fieldname": "task_type"})
	if name and frappe.db.get_value("Custom Field", name, "fieldtype") == "Select":
		frappe.db.set_value("Custom Field", name, {"fieldtype": "Link", "options": "Task Type"})
		frappe.clear_cache(doctype="Task")


def ensure_task_sizes():
	if frappe.db.count("Task Size"):
		return
	for size, estimate, minutes in DEFAULT_TASK_SIZES:
		frappe.get_doc(doctype="Task Size", size=size, estimate=estimate, minutes=minutes).insert(ignore_permissions=True)


def ensure_settings():
	if frappe.db.exists("Singles", {"doctype": "OB Projects Settings"}):
		return
	settings = frappe.get_doc("OB Projects Settings")
	settings.update({"workday_start_hour": 9, "workday_end_hour": 18, "capacity_hours": 8, "daily_digest": 1})
	settings.save(ignore_permissions=True)
