"""A project's tasks in and out of Excel.

Export is the board as it is filtered. Import only ever creates tasks at the
start of the lifecycle: anything further along has to get there through the
lifecycle, so a sheet cannot put a task straight into review. A row whose
subject is already on the project (or earlier in the sheet) is skipped, so the
same sheet can be uploaded twice without making doubles.
"""

from datetime import date, datetime
from io import BytesIO

import frappe
from frappe import _
from frappe.utils import getdate, strip_html

from ob_projects.api.access import assert_internal
from ob_projects.api.boards import get_project_board
from ob_projects.api.concurrency import retry_on_conflict
from ob_projects.api.github import project_repositories
from ob_projects.api.meta import team_members
from ob_projects.api.settings import project_modules, task_sizes, work_natures
from ob_projects.api.tasks import add_task

# Column, the add_task argument it fills. Subject is the only one a row needs.
COLUMNS = (
	("Subject", "subject"),
	("Description", "description"),
	("Type", "task_type"),
	("Nature", "ob_work_nature"),
	("Priority", "priority"),
	("Size", "task_size"),
	("Module", "ob_module"),
	("Assignees", "assignees"),
	("Due Date", "exp_end_date"),
	("Repository", "ob_repository"),
	("Checklist", "checklist"),
)
# Export adds what the sheet cannot set: which task it is and where it stands.
EXPORT_ONLY = ("ID", "Status")
MAX_ROWS = 500
SEPARATOR = ","


@frappe.whitelist()
def export_tasks(project, filters=None):
	"""The board's tasks, as filtered, as an .xlsx download."""
	_assert_project(project)
	cards = get_project_board(project, filters=filters, limit=5000)
	# Not on a board card: what only the sheet needs.
	extra = {
		row.name: row
		for row in frappe.get_all(
			"Task", filters={"name": ["in", [card["name"] for card in cards] or [""]]}, fields=["name", "description", "ob_repository"]
		)
	}
	rows = [[*EXPORT_ONLY, *(label for label, _field in COLUMNS)]]
	for card in cards:
		rows.append(
			[
				card["name"],
				card.get("cycle_status"),
				card.get("subject"),
				strip_html(extra[card["name"]].description or "").strip(),
				card.get("task_type"),
				card.get("ob_work_nature"),
				card.get("priority"),
				card.get("task_size"),
				card.get("ob_module"),
				SEPARATOR.join(person["user"] for person in card.get("assignees") or [] if person),
				card.get("exp_end_date"),
				extra[card["name"]].ob_repository,
				"",
			]
		)
	_send(_workbook(rows, project), f"{_project_title(project)} tasks")


@frappe.whitelist()
def download_template(project):
	"""An empty sheet with the columns import reads, and a second sheet of the values each one accepts."""
	_assert_project(project)
	_send(_workbook([[label for label, _field in COLUMNS]], project), f"{_project_title(project)} task template")


@frappe.whitelist(methods=["POST"])
def preview_import(project, file_url):
	"""What importing the sheet would do, row by row, without creating anything."""
	_assert_project(project)
	return {"rows": _read(project, file_url), "columns": [label for label, _field in COLUMNS]}


@frappe.whitelist(methods=["POST"])
@retry_on_conflict
def import_tasks(project, file_url):
	"""Create a task for every row that is ready; skipped and invalid rows are left out.
	All or nothing: a row that fails while being created rolls the whole import back."""
	_assert_project(project)
	rows = _read(project, file_url)
	created = []
	for row in rows:
		if row["state"] != "ready":
			continue
		card = add_task(project=project, **row["values"])
		created.append(card["name"])
	_discard_upload(file_url)
	return {
		"created": created,
		"skipped": sum(row["state"] == "skipped" for row in rows),
		"invalid": sum(row["state"] == "invalid" for row in rows),
	}


def _read(project, file_url):
	upload = _own_upload(file_url)
	try:
		from frappe.utils.xlsxutils import read_xlsx_file_from_attached_file

		sheet = read_xlsx_file_from_attached_file(filepath=upload.get_full_path())
	except Exception:
		frappe.throw(_("That file couldn't be read as an Excel sheet. Save it as .xlsx and try again."))
	sheet = [row for row in sheet or [] if any(_text(cell) for cell in row)]
	if not sheet:
		frappe.throw(_("The sheet is empty."))

	header = {_text(cell).lower(): index for index, cell in enumerate(sheet[0]) if _text(cell)}
	if "subject" not in header:
		frappe.throw(_("The first row must name the columns, and one of them must be Subject. Download the template to start from."))
	if len(sheet) - 1 > MAX_ROWS:
		frappe.throw(_("A sheet can hold at most {0} tasks.").format(MAX_ROWS))

	lists = _lists(project)
	on_project = {subject.lower() for subject in frappe.get_all("Task", filters={"project": project}, pluck="subject") if subject}
	in_sheet = set()
	rows = []
	for number, cells in enumerate(sheet[1:], start=2):
		raw = {field: _cell(cells, header.get(label.lower())) for label, field in COLUMNS}
		rows.append(_check(number, raw, lists, on_project, in_sheet))
	return rows


def _check(number, raw, lists, on_project, in_sheet):
	values, errors = {}, []
	subject = _text(raw["subject"])
	if not subject:
		errors.append(_("No subject"))

	for field in ("task_type", "ob_work_nature", "priority", "task_size", "ob_module", "ob_repository"):
		text = _text(raw[field])
		if not text:
			continue
		match = lists[field].get(text.lower())
		if match:
			values[field] = match
		else:
			errors.append(_("{0} is not a {1} here").format(text, _("repository") if field == "ob_repository" else _label(field)))

	people = []
	for token in _text(raw["assignees"]).replace(";", SEPARATOR).split(SEPARATOR):
		token = token.strip()
		if not token:
			continue
		person = lists["people"].get(token.lower())
		if person:
			people.append(person)
		else:
			errors.append(_("No one called {0}").format(token))
	if people:
		values["assignees"] = people

	due = raw["exp_end_date"]
	if due not in (None, ""):
		try:
			values["exp_end_date"] = str(due.date() if isinstance(due, datetime) else due if isinstance(due, date) else getdate(_text(due)))
		except Exception:
			errors.append(_("{0} is not a date").format(_text(due)))

	description = _text(raw["description"])
	if description:
		values["description"] = "".join(f"<p>{frappe.utils.escape_html(line)}</p>" for line in description.splitlines() if line.strip())
	checklist = [line.strip(" -•\t") for line in _text(raw["checklist"]).splitlines() if line.strip(" -•\t")]
	if checklist:
		values["checklist"] = checklist

	# Development work goes to GitHub, and with several repositories it has to say which.
	if (
		values.get("task_type") in lists["development_types"]
		and len(lists["repositories"]) > 1
		and not values.get("ob_repository")
	):
		errors.append(_("Development work needs a Repository: one of {0}").format(", ".join(lists["repositories"])))

	state, note = "ready", None
	if errors:
		state = "invalid"
	elif subject.lower() in on_project:
		state, note = "skipped", _("Already on this project")
	elif subject.lower() in in_sheet:
		state, note = "skipped", _("Repeats an earlier row")
	if subject:
		in_sheet.add(subject.lower())
		values["subject"] = subject
	return {"row": number, "subject": subject, "state": state, "errors": errors, "note": note, "values": values}


def _lists(project):
	"""Every value a column accepts, keyed by its lower-cased spelling (names and labels both)."""
	sizes, modules, natures = task_sizes(), project_modules(), work_natures()
	repositories = project_repositories(project)
	people = {}
	for person in team_members():
		for key in (person["user"], person.get("full_name")):
			if key:
				people.setdefault(key.lower(), person["user"])
	types = frappe.get_all("Task Type", fields=["name", "ob_role"])
	return {
		"task_type": {row.name.lower(): row.name for row in types},
		"development_types": {row.name for row in types if (row.ob_role or "Development") == "Development"},
		"ob_work_nature": {key.lower(): row.name for row in natures for key in (row.name, row.nature)},
		"priority": {option.lower(): option for option in _options("Task", "priority")},
		"task_size": {key.lower(): row.name for row in sizes for key in (row.name, row.size)},
		"ob_module": {key.lower(): row.name for row in modules for key in (row.name, row.module_name)},
		"ob_repository": {name.lower(): name for name in repositories},
		"repositories": repositories,
		"people": people,
	}


def _workbook(rows, project):
	"""The tasks sheet, then a Lists sheet of what each column accepts."""
	import xlsxwriter

	from frappe.utils.xlsxutils import make_xlsx

	lists = _lists(project)
	columns = [
		("Type", sorted(set(lists["task_type"].values()))),
		("Nature", list(dict.fromkeys(lists["ob_work_nature"].values()))),
		("Priority", list(dict.fromkeys(lists["priority"].values()))),
		("Size", list(dict.fromkeys(lists["task_size"].values()))),
		("Module", list(dict.fromkeys(lists["ob_module"].values()))),
		("Assignees", sorted(set(lists["people"].values()))),
		("Repository", lists["repositories"]),
	]
	depth = max(len(values) for _label, values in columns)
	reference = [[label for label, _values in columns]] + [
		[values[index] if index < len(values) else None for _label, values in columns] for index in range(depth)
	]

	output = BytesIO()
	book = xlsxwriter.Workbook(output, {"in_memory": True})
	make_xlsx(rows, "Tasks", wb=book)
	make_xlsx(reference, "Lists", wb=book)
	book.close()
	return output.getvalue()


def _send(content, title):
	from frappe.desk.utils import provide_binary_file

	provide_binary_file(title, "xlsx", content)


def _assert_project(project):
	assert_internal()
	if not project or not frappe.has_permission("Project", "read", project):
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	if not frappe.has_permission("Task", "create"):
		frappe.throw(_("Not permitted"), frappe.PermissionError)


def _own_upload(file_url):
	# Only a file this person uploaded themselves is read: any other File could
	# otherwise be read back through the preview.
	name = frappe.db.get_value("File", {"file_url": file_url, "owner": frappe.session.user}, "name")
	if not name:
		frappe.throw(_("Upload the sheet again."))
	return frappe.get_doc("File", name)


def _discard_upload(file_url):
	name = frappe.db.get_value("File", {"file_url": file_url, "owner": frappe.session.user, "attached_to_name": ["is", "not set"]}, "name")
	if name:
		frappe.delete_doc("File", name, ignore_permissions=True)


def _project_title(project):
	return frappe.db.get_value("Project", project, "project_name") or project


def _options(doctype, fieldname):
	return [option for option in (frappe.get_meta(doctype).get_field(fieldname).options or "").split("\n") if option]


def _label(field):
	return {"task_type": _("type"), "ob_work_nature": _("nature"), "priority": _("priority"), "task_size": _("size"), "ob_module": _("module")}[field]


def _cell(cells, index):
	return cells[index] if index is not None and index < len(cells) else None


def _text(value):
	if value is None:
		return ""
	if isinstance(value, float) and value.is_integer():
		value = int(value)
	return str(value).strip()
