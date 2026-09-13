import frappe


def _assert_self_or_system_manager(user):
	"""Check if the current user is accessing their own data or is a System Manager."""
	if user != frappe.session.user and "System Manager" not in frappe.get_roles():
		frappe.throw("Not permitted", frappe.PermissionError)


def _known_delivery_stages():
	"""Dynamically derive delivery stages from the Project doctype's delivery_stage field."""
	return frappe.get_meta("Project").get_field("delivery_stage").options.split("\n")


@frappe.whitelist()
def get_client_board(customer):
	if not frappe.has_permission("Customer", "read", customer):
		frappe.throw("Not permitted", frappe.PermissionError)

	project_names = frappe.get_all("Project", filters={"customer": customer}, pluck="name")
	if not project_names:
		return []

	return frappe.get_all(
		"Task",
		filters={"project": ["in", project_names]},
		fields=[
			"name",
			"subject",
			"project",
			"cycle_status",
			"bounce_count",
			"exp_end_date",
			"task_type",
			"context_module",
			"context_doctype",
			"context_record",
		],
		order_by="modified desc",
	)


@frappe.whitelist()
def get_resource_board(user=None):
	user = user or frappe.session.user
	_assert_self_or_system_manager(user)

	task_names = frappe.get_all(
		"ToDo",
		filters={"reference_type": "Task", "allocated_to": user, "status": "Open"},
		pluck="reference_name",
	)
	if not task_names:
		return []

	return frappe.get_all(
		"Task",
		filters={"name": ["in", task_names]},
		fields=[
			"name",
			"subject",
			"project",
			"cycle_status",
			"bounce_count",
			"exp_end_date",
			"task_type",
			"planned_date",
		],
		order_by="planned_date asc, exp_end_date asc",
	)


@frappe.whitelist()
def get_owner_queue(project_owner=None):
	project_owner = project_owner or frappe.session.user
	_assert_self_or_system_manager(project_owner)

	return frappe.get_all(
		"Task",
		filters={
			"project_owner": project_owner,
			"cycle_status": ["in", ["Submitted for Review", "Owner Review"]],
		},
		fields=[
			"name",
			"subject",
			"project",
			"cycle_status",
			"bounce_count",
			"last_rejection_reason",
			"exp_end_date",
		],
		order_by="bounce_count desc, modified asc",
	)


@frappe.whitelist()
def get_uat_queue(customer):
	if not frappe.has_permission("Customer", "read", customer):
		frappe.throw("Not permitted", frappe.PermissionError)

	uat_queue_rows = frappe.get_all(
		"Client UAT Queue",
		filters={"customer": customer, "client_decision": "Pending"},
		fields=["name", "project", "task", "client_decision", "creation"],
		order_by="creation asc",
	)

	if not uat_queue_rows:
		return []

	# Fetch task subjects to include in response
	task_names = [row["task"] for row in uat_queue_rows]
	task_subjects = frappe.get_all(
		"Task",
		filters={"name": ["in", task_names]},
		fields=["name", "subject"],
	)

	# Create a map of task name to subject
	subject_map = {task["name"]: task["subject"] for task in task_subjects}

	# Merge subjects back into the rows
	for row in uat_queue_rows:
		row["subject"] = subject_map.get(row["task"], "")

	return uat_queue_rows


@frappe.whitelist()
def get_cycle_log(task_name):
	if not frappe.has_permission("Task", "read", task_name):
		frappe.throw("Not permitted", frappe.PermissionError)

	return frappe.get_all(
		"Task Cycle Log",
		filters={"task": task_name},
		fields=["name", "from_status", "to_status", "actor", "actor_role", "reason", "timestamp"],
		order_by="timestamp asc",
	)


@frappe.whitelist()
def get_home_summary(user=None):
	user = user or frappe.session.user
	_assert_self_or_system_manager(user)

	today = frappe.utils.today()
	task_names = frappe.get_all(
		"ToDo",
		filters={"reference_type": "Task", "allocated_to": user, "status": "Open"},
		pluck="reference_name",
	)
	if not task_names:
		return {"due_today": 0, "overdue": 0, "completed_today": 0, "completion_pct": 0}

	due_today = frappe.db.count(
		"Task",
		filters={"name": ["in", task_names], "planned_date": today, "cycle_status": ["!=", "Closed"]},
	)
	overdue = frappe.db.count(
		"Task",
		filters={"name": ["in", task_names], "planned_date": ["<", today], "cycle_status": ["!=", "Closed"]},
	)
	completed_today = frappe.db.count(
		"Task",
		filters={"name": ["in", task_names], "planned_date": today, "cycle_status": "Closed"},
	)
	total_today = due_today + completed_today
	completion_pct = round((completed_today / total_today) * 100, 1) if total_today else 0

	return {
		"due_today": due_today,
		"overdue": overdue,
		"completed_today": completed_today,
		"completion_pct": completion_pct,
	}


@frappe.whitelist()
def get_my_day(date):
	task_names = frappe.get_all(
		"ToDo",
		filters={"reference_type": "Task", "allocated_to": frappe.session.user, "status": "Open"},
		pluck="reference_name",
	)
	if not task_names:
		return []

	return frappe.get_all(
		"Task",
		filters={"name": ["in", task_names], "planned_date": date},
		fields=["name", "subject", "project", "cycle_status", "planned_start", "planned_end"],
		order_by="planned_start asc",
	)


@frappe.whitelist()
def get_standup_radar(user=None, date=None):
	user = user or frappe.session.user
	_assert_self_or_system_manager(user)

	date = date or frappe.utils.today()
	task_names = frappe.get_all(
		"ToDo",
		filters={"reference_type": "Task", "allocated_to": user, "status": "Open"},
		pluck="reference_name",
	)
	if not task_names:
		return []

	return frappe.get_all(
		"Task",
		filters={
			"name": ["in", task_names],
			"planned_date": ["<=", date],
			"cycle_status": ["not in", ["Closed", "Client Approved"]],
		},
		fields=["name", "subject", "project", "cycle_status", "bounce_count", "planned_date"],
		order_by="bounce_count desc, planned_date asc",
	)


@frappe.whitelist()
def get_delivery_pipeline():
	# Get projects using get_list which respects User Permissions
	# (unlike get_all which bypasses permission/User Permission filtering)
	projects = frappe.get_list(
		"Project",
		fields=["name", "project_name", "customer", "delivery_stage"],
		order_by="modified desc",
	)

	known_stages = _known_delivery_stages()
	pipeline = {stage: [] for stage in known_stages}
	for project in projects:
		stage = project["delivery_stage"]
		if stage not in known_stages:
			continue
		pipeline[stage].append(project)
	return pipeline
