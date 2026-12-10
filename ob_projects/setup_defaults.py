"""Records the app needs on every site, created on install and migrate."""

import json

import frappe

from ob_projects.notifications import APP_PATH

WORKSPACE_NAME = "OB Projects"
WORKSPACE_CONTENT = [
	{"id": "ob-header", "type": "header", "data": {"text": '<span class="h4"><b>OB Projects</b></span>', "col": 12}},
	{"id": "ob-shortcut", "type": "shortcut", "data": {"shortcut_name": "Open OB Projects", "col": 4}},
	{"id": "ob-work", "type": "card", "data": {"card_name": "Work", "col": 4}},
	{"id": "ob-setup", "type": "card", "data": {"card_name": "Setup", "col": 4}},
]

DEFAULT_TASK_TYPES = ["Bug", "Print Format", "Report", "Workflow Customization", "Integration", "New Feature", "Training"]
DEFAULT_TASK_SIZES = [("XS", "15 min", 15), ("S", "30 min", 30), ("M", "1 hour", 60), ("L", "2 hours", 120), ("XL", "4+ hours", 240)]
DEFAULT_ACTIVITY_TYPE = "Execution"
# A first guess at how each kind of work reads on a timesheet; editable in Settings.
DEFAULT_ACTIVITY_MAP = {"Training": "Communication", "New Feature": "Planning"}
# The first perks are the ones the company already talked about; every one of
# them is editable in Settings, and the app only ever counts the days.
DEFAULT_MILESTONES = [
	("Kept the week", "Person", 6, "Six days submitted with nothing overdue. Pick the Friday lunch."),
	("Kept the month", "Person", 26, "A full month of kept days. A day off, whenever you want it."),
	("Whole team, whole week", "Team", 6, "Everyone kept every day. Team outing."),
	("Whole team, whole month", "Team", 26, "A month with nobody slipping. The team trip."),
]
DEFAULT_MODULES = [
	("Accounts", "Ledgers, taxes, payments and financial reports"),
	("Sales", "Quotations, orders, invoices and pricing"),
	("Purchase", "Suppliers, purchase orders and bills"),
	("Inventory", "Items, warehouses, stock moves and valuation"),
	("Manufacturing", "BOMs, work orders and production planning"),
	("CRM", "Leads, opportunities and customer follow-up"),
	("HR & Payroll", "Employees, attendance, leave and salaries"),
	("Projects", "Project delivery, tasks and timesheets"),
	("Reports & Dashboards", "Reports, print formats and dashboards"),
	("Integrations", "Data migration, APIs and third-party systems"),
]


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


def ensure_modules():
	"""Modules group work by the part of the client's business it touches. They are
	configurable in Settings; a site with none gets the usual ERP breakdown."""
	if frappe.db.count("OB Project Module"):
		return
	for order, (name, description) in enumerate(DEFAULT_MODULES):
		frappe.get_doc(
			doctype="OB Project Module", module_name=name, description=description, sort_order=order
		).insert(ignore_permissions=True)


DEFAULT_WORK_NATURES = [
	("Configuration", "Set up through the product's own settings"),
	("Extension", "Built on the product with its extension points"),
	("Customization", "Changes to standard forms, reports and flows"),
	("Custom Development", "New code written for this client"),
	("Integration", "Connecting to another system"),
]


def ensure_work_natures():
	"""What kind of work a task is. Configurable in Settings; a site with none gets the usual five."""
	if frappe.db.count("OB Work Nature"):
		return
	for order, (name, description) in enumerate(DEFAULT_WORK_NATURES):
		frappe.get_doc(doctype="OB Work Nature", nature=name, description=description, sort_order=order).insert(
			ignore_permissions=True
		)


def ensure_settings():
	if frappe.db.exists("Singles", {"doctype": "OB Projects Settings"}):
		return
	settings = frappe.get_doc("OB Projects Settings")
	settings.update({"workday_start_hour": 9, "workday_end_hour": 18, "capacity_hours": 8, "daily_digest": 1})
	settings.save(ignore_permissions=True)


def ensure_timesheet_defaults():
	"""Timesheets are built from My Day, where blocks may overlap, so the native
	overlap checks are switched off. Rows still need an activity type, so a
	default and a first mapping from task types are seeded here, along with the
	settings for the owner's review tasks."""
	projects_settings = frappe.get_single("Projects Settings")
	if not (projects_settings.ignore_user_time_overlap and projects_settings.ignore_employee_time_overlap):
		projects_settings.ignore_user_time_overlap = 1
		projects_settings.ignore_employee_time_overlap = 1
		projects_settings.save(ignore_permissions=True)

	settings = frappe.get_doc("OB Projects Settings")
	changed = False
	if settings.create_review_tasks is None:
		settings.create_review_tasks = 1
		changed = True
	if not settings.review_task_size and frappe.db.exists("Task Size", "XS"):
		settings.review_task_size = "XS"
		changed = True
	if not settings.default_activity_type and frappe.db.exists("Activity Type", DEFAULT_ACTIVITY_TYPE):
		settings.default_activity_type = DEFAULT_ACTIVITY_TYPE
		changed = True
	if not settings.activity_type_map:
		for task_type in frappe.get_all("Task Type", pluck="name"):
			activity = DEFAULT_ACTIVITY_MAP.get(task_type, DEFAULT_ACTIVITY_TYPE)
			if frappe.db.exists("Activity Type", activity):
				settings.append("activity_type_map", {"task_type": task_type, "activity_type": activity})
				changed = True
	if changed:
		settings.save(ignore_permissions=True)


def ensure_workspace():
	"""A Desk workspace so people working in ERPNext can jump into OB Projects, and
	so the app's setup records are one click away. Rebuilt on every migrate."""
	workspace = (
		frappe.get_doc("Workspace", WORKSPACE_NAME)
		if frappe.db.exists("Workspace", WORKSPACE_NAME)
		else frappe.new_doc("Workspace")
	)
	workspace.update(
		{
			"name": WORKSPACE_NAME,
			"label": WORKSPACE_NAME,
			"title": WORKSPACE_NAME,
			"module": "OB Projects",
			"icon": "project",
			"public": 1,
			"sequence_id": 20,
			"content": json.dumps(WORKSPACE_CONTENT),
		}
	)
	workspace.set("shortcuts", [])
	workspace.append(
		"shortcuts",
		{"type": "URL", "label": "Open OB Projects", "url": APP_PATH, "color": "Blue", "icon": "project"},
	)
	workspace.set("links", [])
	workspace.append("links", {"type": "Card Break", "label": "Work", "link_count": 2})
	for doctype in ("Task", "Project"):
		workspace.append("links", {"type": "Link", "link_type": "DocType", "link_to": doctype, "label": doctype})
	workspace.append("links", {"type": "Card Break", "label": "Setup", "link_count": 3})
	for doctype in ("OB Project Module", "Task Size", "OB Projects Settings"):
		workspace.append("links", {"type": "Link", "link_type": "DocType", "link_to": doctype, "label": doctype})
	workspace.save(ignore_permissions=True)


def ensure_desk_logo():
	"""Frappe copies an app's logo onto its Desk icon once, at install, and never
	again — so a new logo would never reach Desk without this."""
	logo = frappe.get_hooks("add_to_apps_screen", app_name="ob_projects")[0]["logo"]
	for name in frappe.get_all(
		"Desktop Icon", filters={"app": "ob_projects", "icon_type": "App", "logo_url": ["!=", logo]}, pluck="name"
	):
		icon = frappe.get_doc("Desktop Icon", name)
		icon.logo_url = logo
		icon.save(ignore_permissions=True)


def ensure_streak_milestones():
	"""Seed the perks once. After that they are the company's to change."""
	if frappe.db.count("OB Streak Milestone"):
		return
	for title, scope, days, reward in DEFAULT_MILESTONES:
		frappe.get_doc(
			{
				"doctype": "OB Streak Milestone",
				"title": title,
				"scope": scope,
				"days": days,
				"reward": reward,
				"icon": "trophy" if scope == "Person" else "party-popper",
			}
		).insert(ignore_permissions=True)
