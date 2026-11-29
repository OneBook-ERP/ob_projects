"""A project's knowledge: pages in a tree, each with rich text and files.

The tree is read whole (titles only) and a page is read on its own, so a big
handbook does not ship every page's content to draw the sidebar.
"""

import frappe
from frappe import _

from ob_projects.api.cards import users_info
from ob_projects.api.project_overview import _readable_project

TREE_FIELDS = ["name", "title", "parent_page", "sort_order", "modified", "last_edited_by"]


@frappe.whitelist()
def get_pages(project):
	project = _readable_project(project).name
	return frappe.get_all(
		"OB Project Page", filters={"project": project}, fields=TREE_FIELDS, order_by="sort_order asc, creation asc"
	)


@frappe.whitelist()
def get_page(name):
	page = _page(name)
	files = frappe.get_all(
		"File",
		filters={"attached_to_doctype": "OB Project Page", "attached_to_name": page.name, "is_folder": 0},
		fields=["name", "file_name", "file_url", "file_size", "owner", "creation"],
		order_by="creation desc",
	)
	people = users_info({page.last_edited_by, page.owner, *(row.owner for row in files)})
	return {
		"name": page.name,
		"project": page.project,
		"title": page.title,
		"parent_page": page.parent_page,
		"content": page.content or "",
		"modified": page.modified,
		"created_by": people.get(page.owner),
		"last_edited": people.get(page.last_edited_by),
		"files": [{**row, "uploaded_by": people.get(row.owner)} for row in files],
	}


@frappe.whitelist()
def save_page(project, title, content=None, parent_page=None, name=None):
	_readable_project(project)
	if name:
		page = _page(name)
		if page.project != project:
			frappe.throw(_("This page belongs to another project."))
		page.title = title
		# Renaming from the tree sends no content; that leaves the content alone.
		if content is not None:
			page.content = content
		page.save()
		return get_page(page.name)
	page = frappe.get_doc(
		doctype="OB Project Page",
		project=project,
		title=title,
		content=content or "",
		parent_page=parent_page or None,
		sort_order=_next_order(project, parent_page),
	).insert()
	return get_page(page.name)


@frappe.whitelist()
def move_page(name, parent_page=None, before=None):
	"""Put a page under another (or at the top), before a sibling or at the end."""
	page = _page(name)
	parent_page = parent_page or None
	siblings = frappe.get_all(
		"OB Project Page",
		filters={"project": page.project, "parent_page": parent_page or ["is", "not set"], "name": ["!=", page.name]},
		order_by="sort_order asc, creation asc",
		pluck="name",
	)
	at = siblings.index(before) if before in siblings else len(siblings)
	siblings.insert(at, page.name)
	page.parent_page = parent_page
	page.sort_order = at
	# Moving is not editing: the page's last editor stays who wrote it.
	page.flags.moving = True
	page.save()
	for order, sibling in enumerate(siblings):
		if sibling != page.name:
			frappe.db.set_value("OB Project Page", sibling, "sort_order", order, update_modified=False)
	return get_pages(page.project)


@frappe.whitelist()
def delete_page(name):
	page = _page(name)
	project = page.project
	page.delete()
	return get_pages(project)


def _page(name):
	page = frappe.get_doc("OB Project Page", name)
	_readable_project(page.project)
	page.check_permission("read")
	return page


def _next_order(project, parent_page):
	orders = frappe.get_all(
		"OB Project Page",
		filters={"project": project, "parent_page": parent_page or ["is", "not set"]},
		pluck="sort_order",
	)
	return max(orders) + 1 if orders else 0
