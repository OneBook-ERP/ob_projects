"""Blocks: who is working on what, when.

A block is one sitting of one person's day. It may carry a task — a task can
have several blocks, split across a day or across days, one per person working
on it — or no task at all, for standup and other time that belongs to nobody's
board. The timelines draw blocks, and the day's timesheet is made of them.

A task's own `planned_date` is kept in step with its blocks so the boards can
still filter by the day work is planned for.
"""

from datetime import datetime, time, timedelta

import frappe
from frappe import _
from frappe.utils import add_days, cint, get_datetime, getdate, now_datetime

from ob_projects.api.access import assert_internal, is_system_manager
from ob_projects.api.cards import users_info
from ob_projects.api.concurrency import retry_on_conflict

BLOCK_FIELDS = [
	"name",
	"user",
	"entry_date",
	"from_time",
	"to_time",
	"task",
	"project",
	"activity_type",
	"title",
	"timesheet",
	"reference_doctype",
	"reference_name",
	"reference_url",
	"meet_link",
]

# Start work books this long when a task has no size, and never more than a day.
DEFAULT_PLACED_MINUTES = 60
MAX_PLACED_MINUTES = 8 * 60
PLACE_WITHIN_DAYS = 14


@frappe.whitelist(methods=["POST"])
@retry_on_conflict
def create_block(
	from_time,
	to_time,
	task=None,
	title=None,
	user=None,
	project=None,
	activity_type=None,
	reference_doctype=None,
	reference_name=None,
	reference_url=None,
):
	"""Put work in someone's day. With a task, the person is put on it as well.

	A block can instead be booked against another app's record (`reference_*`),
	for work that app lists on My Day through `ob_projects_day_sources`.
	"""
	return add_block(
		from_time,
		to_time,
		task=task,
		title=title,
		user=user,
		project=project,
		activity_type=activity_type,
		reference_doctype=reference_doctype,
		reference_name=reference_name,
		reference_url=reference_url,
	)


def add_block(
	from_time,
	to_time,
	task=None,
	title=None,
	user=None,
	project=None,
	activity_type=None,
	reference_doctype=None,
	reference_name=None,
	reference_url=None,
):
	"""create_block without the retry, for callers that already wear one."""
	assert_internal()
	user = _writable_user(user)
	assert_day_open(user, getdate(from_time))
	if reference_doctype or reference_name:
		assert_can_reference(reference_doctype, reference_name, reference_url)

	if task:
		_assert_can_schedule(task)
		_ensure_assigned(task, user)
	elif not (title or "").strip():
		frappe.throw(_("Say what the time was for."))

	block = frappe.get_doc(
		doctype="OB Time Entry",
		user=user,
		from_time=from_time,
		to_time=to_time,
		task=task or None,
		project=project or None,
		title=(title or "").strip() or None,
		reference_doctype=reference_doctype or None,
		reference_name=reference_name or None,
		reference_url=reference_url or None,
		# A task block leaves this empty and follows the task, so changing the
		# mapping or the task's own override still reaches work already planned.
		activity_type=activity_type or (None if task else _activity_for(None)),
	)
	block.insert()
	_sync_task_plan(block.task)
	return _block(block.name)


def place_in_day(task_name, user):
	"""Book a task into the person's next free stretch long enough for its size.

	From now if today still has room inside working hours, otherwise from the
	start of the next working day whose timesheet is still open. Nothing is
	booked when the person already has time ahead on this task, or when two
	weeks hold no gap that long. Returns the block, or None.
	"""
	now = now_datetime()
	if frappe.db.exists("OB Time Entry", {"task": task_name, "user": user, "to_time": [">", now]}):
		return None
	size = frappe.db.get_value("Task", task_name, "task_size")
	minutes = cint(frappe.db.get_value("Task Size", size, "minutes")) if size else 0
	length = timedelta(minutes=min(MAX_PLACED_MINUTES, max(15, minutes or DEFAULT_PLACED_MINUTES)))

	settings = frappe.get_cached_doc("OB Projects Settings")
	start_hour, end_hour = cint(settings.workday_start_hour), cint(settings.workday_end_hour) or 18
	per_week = cint(settings.working_days_per_week) or 6
	for offset in range(PLACE_WITHIN_DAYS):
		day = getdate(add_days(now, offset))
		if day.weekday() >= per_week or frappe.db.exists(
			"Timesheet", {"user": user, "start_date": day, "docstatus": 1}
		):
			continue
		cursor = datetime.combine(day, time(start_hour))
		if offset == 0:
			cursor = max(cursor, _next_quarter(now))
		day_end = datetime.combine(day, time(min(end_hour, 23)))
		for busy in frappe.get_all(
			"OB Time Entry",
			filters={"user": user, "entry_date": day},
			fields=["from_time", "to_time"],
			order_by="from_time asc",
		):
			if get_datetime(busy.from_time) >= cursor + length:
				break
			cursor = max(cursor, get_datetime(busy.to_time))
		if cursor + length <= day_end:
			return add_block(cursor, cursor + length, task=task_name, user=user)
	return None


def _next_quarter(moment):
	moment = moment.replace(second=0, microsecond=0)
	return moment + timedelta(minutes=-moment.minute % 15)


@frappe.whitelist(methods=["POST"])
@retry_on_conflict
def move_block(name, from_time, to_time, user=None):
	"""Drag or resize: the same work, at another time or in someone else's row."""
	assert_internal()
	block = _writable_block(name)
	assert_day_open(block.user, getdate(block.from_time))
	assert_day_open(block.user, getdate(from_time))

	previous_task = block.task
	if user and user != block.user:
		_writable_user(user)
		assert_day_open(user, getdate(from_time))
		if block.task:
			_ensure_assigned(block.task, user)
		block.user = user
	block.update({"from_time": from_time, "to_time": to_time})
	block.save()
	_sync_task_plan(previous_task)
	return _block(block.name)


@frappe.whitelist(methods=["POST"])
@retry_on_conflict
def describe_block(name, title=None, project=None, activity_type=None):
	"""What a block is for: its own words, its project, the activity it is logged as."""
	assert_internal()
	block = _writable_block(name)
	if block.timesheet:
		frappe.throw(_("This time is on a submitted timesheet. Change it in Desk."))
	block.update(
		{
			"title": (title or "").strip() or block.title,
			"project": project or None,
			"activity_type": activity_type or None,
		}
	)
	block.save()
	return _block(block.name)


@frappe.whitelist()
def loggable_tasks():
	"""The open tasks someone is on, to log time against. Not just the ones without
	a time yet: a task already planned for later still gets worked on today."""
	assert_internal()
	names = frappe.get_all(
		"ToDo",
		filters={"reference_type": "Task", "allocated_to": frappe.session.user, "status": "Open"},
		pluck="reference_name",
	)
	if not names:
		return []
	tasks = frappe.get_all(
		"Task",
		filters={"name": ["in", names], "cycle_status": ["!=", "Closed"], "status": ["!=", "Cancelled"], "is_group": 0},
		fields=["name", "subject", "project", "cycle_status"],
		order_by="modified desc",
	)
	titles = dict(
		frappe.get_all(
			"Project", filters={"name": ["in", {task.project for task in tasks if task.project}]}, fields=["name", "project_name"], as_list=True
		)
	)
	for task in tasks:
		task.project_name = titles.get(task.project)
	return tasks


@frappe.whitelist()
def get_task_blocks(task_name):
	"""Every sitting on one task, for the task panel."""
	assert_internal()
	return task_blocks([task_name])


@frappe.whitelist(methods=["POST"])
@retry_on_conflict
def split_block(name, at_time):
	"""Stopped part way: the block ends where the work stopped, and the rest
	becomes a second sitting to drop wherever it resumed."""
	assert_internal()
	block = _writable_block(name)
	assert_day_open(block.user, getdate(block.from_time))

	start, end, at = get_datetime(block.from_time), get_datetime(block.to_time), get_datetime(at_time)
	if not start < at < end:
		frappe.throw(_("Split the block at a time inside it."))

	rest = frappe.copy_doc(block)
	block.to_time = at
	block.save()
	rest.update({"from_time": at, "to_time": end, "timesheet": None})
	rest.insert()
	return {"block": _block(block.name), "rest": _block(rest.name)}


@frappe.whitelist(methods=["POST"])
@retry_on_conflict
def delete_block(name):
	"""Take the work off the timeline. The task keeps its people."""
	assert_internal()
	block = _writable_block(name)
	assert_day_open(block.user, getdate(block.from_time))
	task = block.task
	block.delete()
	_sync_task_plan(task)
	return {"name": name}


def assert_can_reference(doctype, name, url=None):
	"""A block may point at any record its person can read, and only open a page on this site."""
	if not (doctype and name):
		frappe.throw(_("A reference needs both a type and a name."))
	if not frappe.has_permission(doctype, "read", name):
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	# A path, not a URL: "//host" and "https://…" would leave the site.
	if url and (not url.startswith("/") or url.startswith("//")):
		frappe.throw(_("A reference URL must be a path on this site."))


def blocks_for(users, start, end, project=None):
	"""Every block for these people between two dates, newest information first."""
	filters = [
		["user", "in", list(users) or [""]],
		["entry_date", ">=", getdate(start)],
		["entry_date", "<=", getdate(end)],
	]
	if project:
		filters.append(["project", "=", project])
	rows = frappe.get_all("OB Time Entry", filters=filters, fields=BLOCK_FIELDS, order_by="from_time asc")
	return _decorate(rows)


def task_blocks(task_names):
	if not task_names:
		return []
	return _decorate(
		frappe.get_all(
			"OB Time Entry",
			filters={"task": ["in", task_names]},
			fields=BLOCK_FIELDS,
			order_by="from_time asc",
		)
	)


def assert_day_open(user, date):
	"""A day that has gone to a timesheet is a record of what happened."""
	submitted = frappe.db.exists(
		"Timesheet", {"user": user, "start_date": getdate(date), "docstatus": 1}
	)
	if submitted:
		frappe.throw(
			_("{0} is on submitted timesheet {1}. Change it in Desk.").format(
				frappe.format(getdate(date), {"fieldtype": "Date"}), submitted
			)
		)


def _decorate(rows):
	tasks = {
		task.name: task
		for task in frappe.get_all(
			"Task",
			filters={"name": ["in", [row.task for row in rows if row.task] or [""]]},
			fields=["name", "subject", "cycle_status", "bounce_count", "task_size", "project"],
		)
	}
	projects = dict(
		frappe.get_all(
			"Project",
			filters={"name": ["in", [row.project for row in rows if row.project] or [""]]},
			fields=["name", "project_name"],
			as_list=True,
		)
	)
	people = users_info({row.user for row in rows})
	for row in rows:
		task = tasks.get(row.task) or {}
		row.subject = task.get("subject")
		row.cycle_status = task.get("cycle_status")
		row.bounce_count = task.get("bounce_count")
		row.task_size = task.get("task_size")
		row.project_name = projects.get(row.project)
		row.person = people.get(row.user)
		row.locked = bool(row.timesheet)
	return rows


def _block(name):
	[row] = _decorate(frappe.get_all("OB Time Entry", filters={"name": name}, fields=BLOCK_FIELDS))
	return row


def _sync_task_plan(task_name):
	"""Boards filter by the day a task is planned for: the first day it has a block."""
	if not task_name:
		return
	first = frappe.db.get_value(
		"OB Time Entry", {"task": task_name}, ["entry_date", "from_time", "to_time"], order_by="from_time asc"
	)
	planned_date, planned_start, planned_end = first or (None, None, None)
	frappe.db.set_value(
		"Task",
		task_name,
		{"planned_date": planned_date, "planned_start": planned_start, "planned_end": planned_end},
		update_modified=False,
	)


def _writable_block(name):
	block = frappe.get_doc("OB Time Entry", name)
	if block.user != frappe.session.user and not is_system_manager():
		frappe.throw(_("That block is in someone else's day."), frappe.PermissionError)
	return block


def _writable_user(user):
	user = user or frappe.session.user
	if user != frappe.session.user and not frappe.has_permission("Task", "write"):
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	return user


def _assert_can_schedule(task_name):
	if not frappe.has_permission("Task", "write", task_name):
		frappe.throw(_("Not permitted"), frappe.PermissionError)


def _ensure_assigned(task_name, user):
	"""Scheduling work for someone puts them on the task, alongside whoever else is."""
	from frappe.desk.form import assign_to

	already = frappe.db.exists(
		"ToDo", {"reference_type": "Task", "reference_name": task_name, "allocated_to": user, "status": "Open"}
	)
	if already:
		return
	assign_to.add(
		{
			"assign_to": [user],
			"doctype": "Task",
			"name": task_name,
			"description": frappe.db.get_value("Task", task_name, "subject"),
		}
	)


def _activity_for(task_name):
	from ob_projects.api.timesheets import activity_type_for

	if not task_name:
		return activity_type_for({})
	task = frappe.db.get_value("Task", task_name, ["task_type", "ob_activity_type"], as_dict=True)
	return activity_type_for(task)

