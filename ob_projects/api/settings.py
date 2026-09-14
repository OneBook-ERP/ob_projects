import frappe
from frappe import _
from frappe.utils import cint, flt

from ob_projects.api.access import assert_internal

MANAGER_ROLES = {"System Manager", "Projects Manager"}


def can_manage():
	return bool(MANAGER_ROLES & set(frappe.get_roles()))


def workday():
	settings = frappe.get_cached_doc("OB Projects Settings")
	return {
		"start_hour": cint(settings.workday_start_hour),
		"end_hour": cint(settings.workday_end_hour) or 18,
		"capacity_hours": flt(settings.capacity_hours) or 8,
	}


def task_sizes():
	return frappe.get_all("Task Size", fields=["name", "size", "estimate", "minutes"], order_by="minutes asc, size asc")


@frappe.whitelist()
def get_workspace_settings():
	assert_internal()
	settings = frappe.get_cached_doc("OB Projects Settings")
	size_use = dict(frappe.db.sql("select task_size, count(*) from `tabTask` where ifnull(task_size, '') != '' group by task_size"))
	type_use = dict(frappe.db.sql("select task_type, count(*) from `tabTask` where ifnull(task_type, '') != '' group by task_type"))
	return {
		"can_manage": can_manage(),
		"workday_start_hour": cint(settings.workday_start_hour),
		"workday_end_hour": cint(settings.workday_end_hour),
		"capacity_hours": flt(settings.capacity_hours),
		"daily_digest": bool(settings.daily_digest),
		"task_sizes": [{**row, "in_use": size_use.get(row.name, 0)} for row in task_sizes()],
		"task_types": [
			{"name": row.name, "description": row.description, "in_use": type_use.get(row.name, 0)}
			for row in frappe.get_all("Task Type", fields=["name", "description"], order_by="name asc")
		],
	}


@frappe.whitelist(methods=["POST"])
def save_working_hours(workday_start_hour, workday_end_hour, capacity_hours, daily_digest):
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
		if row.get("name"):
			frappe.db.set_value("Task Type", row["name"], "description", description)
			continue
		label = (row.get("label") or "").strip()
		if not label:
			frappe.throw(_("Every task type needs a name."))
		if frappe.db.exists("Task Type", label):
			frappe.throw(_("There's already a task type called {0}.").format(label))
		task_type = frappe.new_doc("Task Type")
		task_type.set("__newname", label)
		task_type.description = description
		task_type.insert(ignore_permissions=True)
	return get_workspace_settings()


def _assert_can_manage():
	assert_internal()
	if not can_manage():
		frappe.throw(_("Only Projects Managers and System Managers can change workspace settings."), frappe.PermissionError)
