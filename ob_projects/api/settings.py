import frappe
from frappe import _
from frappe.utils import cint, flt

from ob_projects.api.access import assert_internal

MANAGER_ROLES = {"System Manager", "Projects Manager"}
# Whose contribution an hour on a task type counts toward (api/contribution.py).
ROLES = ("Development", "Implementation", "Not counted")


def can_manage():
	return bool(MANAGER_ROLES & set(frappe.get_roles()))


def workday():
	settings = frappe.get_cached_doc("OB Projects Settings")
	return {
		"start_hour": cint(settings.workday_start_hour),
		"end_hour": cint(settings.workday_end_hour) or 18,
		"capacity_hours": flt(settings.capacity_hours) or 8,
	}


def project_modules():
	return frappe.get_all(
		"OB Project Module",
		fields=["name", "module_name", "description", "sort_order"],
		order_by="sort_order asc, module_name asc",
	)


def work_natures():
	return frappe.get_all(
		"OB Work Nature", fields=["name", "nature", "description", "sort_order"], order_by="sort_order asc, nature asc"
	)


def task_sizes():
	return frappe.get_all("Task Size", fields=["name", "size", "estimate", "minutes"], order_by="minutes asc, size asc")


@frappe.whitelist()
def get_workspace_settings():
	assert_internal()
	settings = frappe.get_cached_doc("OB Projects Settings")
	size_use = dict(frappe.db.sql("select task_size, count(*) from `tabTask` where ifnull(task_size, '') != '' group by task_size"))
	module_use = dict(frappe.db.sql("select ob_module, count(*) from `tabTask` where ifnull(ob_module, '') != '' group by ob_module"))
	nature_use = dict(
		frappe.db.sql("select ob_work_nature, count(*) from `tabTask` where ifnull(ob_work_nature, '') != '' group by ob_work_nature")
	)
	type_use = dict(frappe.db.sql("select task_type, count(*) from `tabTask` where ifnull(task_type, '') != '' group by task_type"))
	return {
		"can_manage": can_manage(),
		"workday_start_hour": cint(settings.workday_start_hour),
		"workday_end_hour": cint(settings.workday_end_hour),
		"capacity_hours": flt(settings.capacity_hours),
		"working_days_per_week": cint(settings.working_days_per_week) or 6,
		"overhead_multiplier": flt(settings.overhead_multiplier) or 1,
		"service_item": settings.service_item,
		"daily_digest": bool(settings.daily_digest),
		"default_activity_type": settings.default_activity_type,
		"create_review_tasks": bool(settings.create_review_tasks),
		"auto_submit_timesheets": bool(settings.auto_submit_timesheets),
		"auto_submit_time": str(settings.auto_submit_time or "12:00:00")[:5],
		"review_task_size": settings.review_task_size,
		"contribution_weights": {
			"sales_weight": flt(settings.sales_weight),
			"development_weight": flt(settings.development_weight),
			"implementation_weight": flt(settings.implementation_weight),
		},
		"activity_types": frappe.get_all("Activity Type", filters={"disabled": 0}, pluck="name", order_by="name asc"),
		"activity_type_map": [
			{"task_type": row.task_type, "activity_type": row.activity_type} for row in settings.activity_type_map
		],
		"task_sizes": [{**row, "in_use": size_use.get(row.name, 0)} for row in task_sizes()],
		"modules": [{**row, "in_use": module_use.get(row.name, 0)} for row in project_modules()],
		"work_natures": [{**row, "in_use": nature_use.get(row.name, 0)} for row in work_natures()],
		"task_types": [
			{
				"name": row.name,
				"description": row.description,
				"role": row.ob_role or "Development",
				"in_use": type_use.get(row.name, 0),
			}
			for row in frappe.get_all("Task Type", fields=["name", "description", "ob_role"], order_by="name asc")
		],
	}


@frappe.whitelist(methods=["POST"])
def save_working_hours(
	workday_start_hour,
	workday_end_hour,
	capacity_hours,
	daily_digest,
	working_days_per_week=None,
	overhead_multiplier=None,
):
	_assert_can_manage()
	settings = frappe.get_doc("OB Projects Settings")
	settings.update(
		{
			"workday_start_hour": cint(workday_start_hour),
			"workday_end_hour": cint(workday_end_hour),
			"capacity_hours": flt(capacity_hours),
			"daily_digest": 1 if frappe.parse_json(daily_digest) else 0,
		}
	)
	if working_days_per_week is not None:
		days = cint(working_days_per_week)
		if not 1 <= days <= 7:
			frappe.throw(_("A week has between one and seven working days."))
		settings.working_days_per_week = days
	if overhead_multiplier is not None:
		settings.overhead_multiplier = flt(overhead_multiplier) or 1
	settings.save(ignore_permissions=True)
	return get_workspace_settings()


@frappe.whitelist(methods=["POST"])
def save_timesheet_settings(
	default_activity_type,
	activity_type_map,
	create_review_tasks=None,
	review_task_size=None,
	auto_submit_timesheets=None,
	auto_submit_time=None,
):
	"""Which activity each kind of task is logged as, whether reviewing is a task of
	its own, and whether unsubmitted days go in by themselves at a set time."""
	_assert_can_manage()
	settings = frappe.get_doc("OB Projects Settings")
	settings.default_activity_type = default_activity_type or None
	if auto_submit_timesheets is not None:
		settings.auto_submit_timesheets = 1 if frappe.parse_json(auto_submit_timesheets) else 0
	if auto_submit_time:
		settings.auto_submit_time = auto_submit_time
	if create_review_tasks is not None:
		settings.create_review_tasks = 1 if frappe.parse_json(create_review_tasks) else 0
	settings.review_task_size = review_task_size or None
	settings.set("activity_type_map", [])
	seen = set()
	for row in frappe.parse_json(activity_type_map) or []:
		task_type, activity_type = row.get("task_type"), row.get("activity_type")
		if not (task_type and activity_type) or task_type in seen:
			continue
		seen.add(task_type)
		settings.append("activity_type_map", {"task_type": task_type, "activity_type": activity_type})
	settings.save(ignore_permissions=True)
	return get_workspace_settings()


@frappe.whitelist(methods=["POST"])
def save_task_sizes(sizes):
	"""Replace the size list. Rows keep their `name` when they already exist; renaming updates every task using it."""
	_assert_can_manage()
	rows = frappe.parse_json(sizes) or []
	labels = [(row.get("size") or "").strip() for row in rows]
	if not all(labels):
		frappe.throw(_("Every size needs a name."))
	if len({label.lower() for label in labels}) != len(labels):
		frappe.throw(_("Each size needs a different name."))

	keep = {row.get("name") for row in rows if row.get("name")}
	for name in frappe.get_all("Task Size", pluck="name"):
		if name in keep:
			continue
		used = frappe.db.count("Task", {"task_size": name})
		if used:
			frappe.throw(_("{0} is used by {1} tasks. Move them to another size first.").format(name, used))
		frappe.delete_doc("Task Size", name, ignore_permissions=True)

	for row, label in zip(rows, labels):
		name = row.get("name")
		if name and name.lower() != label.lower():
			frappe.rename_doc("Task Size", name, label, force=True)
			name = label
		size = frappe.get_doc("Task Size", name) if name else frappe.new_doc("Task Size")
		size.update({"size": label, "estimate": (row.get("estimate") or "").strip(), "minutes": cint(row.get("minutes"))})
		size.save(ignore_permissions=True)
	return get_workspace_settings()


@frappe.whitelist(methods=["POST"])
def save_modules(modules):
	"""Replace the module list, in the order given. Renaming a module carries its tasks with it."""
	_assert_can_manage()
	_replace_ordered_list("OB Project Module", "module_name", "ob_module", "module", modules)
	return get_workspace_settings()


@frappe.whitelist(methods=["POST"])
def save_work_natures(natures):
	"""Replace the natures of work, in the order given. Renaming one carries its tasks with it."""
	_assert_can_manage()
	_replace_ordered_list("OB Work Nature", "nature", "ob_work_nature", "nature of work", natures)
	return get_workspace_settings()


def _replace_ordered_list(doctype, label_field, task_field, noun, rows):
	rows = frappe.parse_json(rows) or []
	labels = [(row.get(label_field) or "").strip() for row in rows]
	if not all(labels):
		frappe.throw(_("Every {0} needs a name.").format(noun))
	if len({label.lower() for label in labels}) != len(labels):
		frappe.throw(_("Each {0} needs a different name.").format(noun))

	keep = {row.get("name") for row in rows if row.get("name")}
	for name in frappe.get_all(doctype, pluck="name"):
		if name in keep:
			continue
		used = frappe.db.count("Task", {task_field: name})
		if used:
			frappe.throw(_("{0} is used by {1} tasks. Move them elsewhere first.").format(name, used))
		frappe.delete_doc(doctype, name, ignore_permissions=True)

	for order, (row, label) in enumerate(zip(rows, labels)):
		name = row.get("name")
		if name and name != label:
			frappe.rename_doc(doctype, name, label, force=True)
			name = label
		doc = frappe.get_doc(doctype, name) if name else frappe.new_doc(doctype)
		doc.update({label_field: label, "description": (row.get("description") or "").strip() or None, "sort_order": order})
		doc.save(ignore_permissions=True)


@frappe.whitelist(methods=["POST"])
def save_task_types(types):
	"""Replace the task type list: existing rows keep their name, new rows carry a `label`."""
	_assert_can_manage()
	rows = frappe.parse_json(types) or []
	keep = {row.get("name") for row in rows if row.get("name")}
	for name in frappe.get_all("Task Type", pluck="name"):
		if name in keep:
			continue
		used = frappe.db.count("Task", {"task_type": name})
		if used:
			frappe.throw(_("{0} is used by {1} tasks. Change those tasks first.").format(name, used))
		frappe.delete_doc("Task Type", name, ignore_permissions=True)

	for row in rows:
		description = (row.get("description") or "").strip() or None
		role = row.get("role") if row.get("role") in ROLES else "Development"
		if row.get("name"):
			frappe.db.set_value(
				"Task Type", row["name"], {"description": description, "ob_role": role}
			)
			continue
		label = (row.get("label") or "").strip()
		if not label:
			frappe.throw(_("Every task type needs a name."))
		if frappe.db.exists("Task Type", label):
			frappe.throw(_("There's already a task type called {0}.").format(label))
		task_type = frappe.new_doc("Task Type")
		task_type.set("__newname", label)
		task_type.description = description
		task_type.ob_role = role
		task_type.insert(ignore_permissions=True)
	return get_workspace_settings()


def _assert_can_manage():
	assert_internal()
	if not can_manage():
		frappe.throw(_("Only Projects Managers and System Managers can change workspace settings."), frappe.PermissionError)
