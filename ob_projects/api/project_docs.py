"""Every file on a project in one place: the project's own, its tasks', its
knowledge pages', and the screenshots attached to send-backs, each saying where
it lives.

Files stay where they were attached — a task's spec is still on the task — so
this is a view, not a store. A category is the only thing it adds.
"""

import frappe
from frappe import _

from ob_projects.api.cards import VOICE_NOTE_PREFIX, users_info
from ob_projects.api.project_overview import _readable_project

CATEGORIES = ("SoW", "Spec", "Design", "Sign-off", "Meeting notes", "Other")
FILE_FIELDS = [
	"name",
	"file_name",
	"file_url",
	"file_size",
	"is_private",
	"owner",
	"creation",
	"attached_to_doctype",
	"attached_to_name",
	"ob_doc_category",
]


@frappe.whitelist()
def get_project_docs(project):
	project = _readable_project(project).name
	tasks = dict(
		frappe.get_all("Task", filters={"project": project}, fields=["name", "subject"], as_list=True)
	)
	files = _files_on_project(project, tasks)
	people = users_info({row.owner for row in files})
	for row in files:
		row.uploaded_by = people.get(row.owner)
		row.is_voice_note = (row.file_name or "").startswith(VOICE_NOTE_PREFIX)
	files.sort(key=lambda row: str(row.creation), reverse=True)
	return {"files": files, "categories": CATEGORIES}


@frappe.whitelist()
def set_doc_category(project, file, category=None):
	project = _readable_project(project).name
	if category and category not in CATEGORIES:
		frappe.throw(_("{0} is not a document category.").format(category))
	tasks = frappe.get_all("Task", filters={"project": project}, pluck="name")
	if file not in {row.name for row in _files_on_project(project, dict.fromkeys(tasks, ""))}:
		frappe.throw(_("That file is not on this project."), frappe.PermissionError)
	# Filing a document is not editing it: anyone who can see the project may
	# sort its files, whoever uploaded them.
	frappe.db.set_value("File", file, "ob_doc_category", category or None)
	return category


def _files_on_project(project, tasks):
	"""tasks: {name: subject} for every task on the project."""
	files = []
	for row in frappe.get_all(
		"File", filters={"attached_to_doctype": "Project", "attached_to_name": project, "is_folder": 0}, fields=FILE_FIELDS
	):
		row.source, row.task, row.source_label = "project", None, _("Project")
		files.append(row)
	pages = dict(
		frappe.get_all("OB Project Page", filters={"project": project}, fields=["name", "title"], as_list=True)
	)
	if pages:
		for row in frappe.get_all(
			"File",
			filters={"attached_to_doctype": "OB Project Page", "attached_to_name": ["in", list(pages)], "is_folder": 0},
			fields=FILE_FIELDS,
		):
			row.source, row.task, row.page, row.source_label = "page", None, row.attached_to_name, pages[row.attached_to_name]
			files.append(row)
	if not tasks:
		return files
	for row in frappe.get_all(
		"File",
		filters={"attached_to_doctype": "Task", "attached_to_name": ["in", list(tasks)], "is_folder": 0},
		fields=FILE_FIELDS,
	):
		row.source, row.task, row.source_label = "task", row.attached_to_name, tasks[row.attached_to_name]
		files.append(row)
	logs = dict(
		frappe.get_all("Task Cycle Log", filters={"task": ["in", list(tasks)]}, fields=["name", "task"], as_list=True)
	)
	if logs:
		for row in frappe.get_all(
			"File",
			filters={"attached_to_doctype": "Task Cycle Log", "attached_to_name": ["in", list(logs)], "is_folder": 0},
			fields=FILE_FIELDS,
		):
			# A send-back's screenshots are evidence for that round, kept on its log row.
			row.source, row.task = "send_back", logs[row.attached_to_name]
			row.source_label = tasks[row.task]
			files.append(row)
	return files
