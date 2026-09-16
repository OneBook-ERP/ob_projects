"""Module roll-ups: how each part of the client's system is progressing."""

import frappe
from frappe.query_builder.functions import Count

from ob_projects.api.access import assert_internal
from ob_projects.api.boards import CLIENT_STATUSES, DONE_STATUSES, REVIEW_STATUSES
from ob_projects.api.cards import get_task_cards

NO_MODULE = "__none__"


@frappe.whitelist()
def get_module_progress(project=None, customer=None):
	"""One row per module — totals, done, in review, with the client, blocked and overdue."""
	assert_internal()
	modules = frappe.get_all(
		"OB Project Module",
		fields=["name", "module_name", "description"],
		order_by="sort_order asc, module_name asc",
	)
	rows = {module.name: _blank(module.name, module.module_name, module.description) for module in modules}
	rows[NO_MODULE] = _blank(NO_MODULE, "No module", "Tasks nobody has filed under a module yet")

	for module, status, bounced, needs_clarification, overdue, count in _tallies(_scope(project, customer)):
		row = rows.get(module or NO_MODULE)
		if not row:
			# A module deleted from Settings while tasks still point at it.
			row = rows.setdefault(module, _blank(module, module, None))
		row["total"] += count
		if status in DONE_STATUSES:
			row["done"] += count
		elif status in REVIEW_STATUSES:
			row["in_review"] += count
		elif status in CLIENT_STATUSES:
			row["with_client"] += count
		elif status == "Created":
			row["not_started"] += count
		else:
			row["in_progress"] += count
		if status not in DONE_STATUSES:
			row["open"] += count
			row["blocked"] += count if (bounced or needs_clarification) else 0
			row["overdue"] += count if overdue else 0

	ordered = [rows[module.name] for module in modules] + [
		row for key, row in rows.items() if key not in {module.name for module in modules}
	]
	for row in ordered:
		row["done_pct"] = round(row["done"] / row["total"] * 100) if row["total"] else 0
	return [row for row in ordered if row["total"] or row["key"] != NO_MODULE]


@frappe.whitelist()
def get_module_tasks(module, project=None, customer=None, limit=200):
	"""The tasks behind one module row, newest first."""
	assert_internal()
	filters = _scope(project, customer)
	filters.append(["ob_module", "is", "not set"] if module == NO_MODULE else ["ob_module", "=", module])
	return get_task_cards(filters, order_by="modified desc", limit=int(limit))


def _scope(project, customer):
	if project:
		return [["project", "=", project]]
	if customer:
		projects = frappe.get_all("Project", filters={"customer": customer}, pluck="name")
		return [["project", "in", projects or [""]]]
	return []


def _tallies(filters):
	task = frappe.qb.DocType("Task")
	overdue = (task.exp_end_date.notnull()) & (task.exp_end_date < frappe.utils.today())
	query = (
		frappe.qb.from_(task)
		.select(task.ob_module, task.cycle_status, task.bounce_count > 0, task.needs_clarification, overdue, Count("*"))
		.groupby(task.ob_module, task.cycle_status, task.bounce_count > 0, task.needs_clarification, overdue)
	)
	for field, operator, value in filters:
		query = query.where(task[field].isin(value) if operator == "in" else task[field] == value)
	return query.run()


def _blank(key, label, description):
	return {
		"key": key,
		"label": label,
		"description": description,
		"total": 0,
		"open": 0,
		"done": 0,
		"in_review": 0,
		"with_client": 0,
		"in_progress": 0,
		"not_started": 0,
		"blocked": 0,
		"overdue": 0,
	}
