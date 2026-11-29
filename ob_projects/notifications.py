"""Task notifications, delivered through Frappe's own Notification Log.

Using the native log gives one inbox: the same entries show in OB Projects'
bell, in Desk's bell and — per each person's Notification Settings — by email.
Frappe's "Alert" type never emails, so OB Projects registers its own type.
"""

import frappe
from frappe.desk.doctype.notification_log.notification_log import enqueue_create_notification
from frappe.desk.doctype.notification_settings.notification_settings import is_notifications_enabled
from frappe.utils import escape_html, get_fullname, get_url, strip_html, today

NOTIFICATION_TYPE = "Task Update"
APP_PATH = "/ob-projects"
DONE_STATUSES = ["Client Approved", "Closed"]


def ensure_notification_type():
	"""Register the type. Existing email subscribers get it only on first creation, so a
	later migrate never re-subscribes someone who switched these emails off."""
	if frappe.db.exists("Notification Type", NOTIFICATION_TYPE):
		return
	frappe.get_doc(doctype="Notification Type", type_name=NOTIFICATION_TYPE, enabled=1).insert(ignore_permissions=True)
	for name in frappe.get_all("Notification Settings", filters={"enable_email_notifications": 1}, pluck="name"):
		settings = frappe.get_doc("Notification Settings", name)
		settings.append("email_notification_types", {"notification_type": NOTIFICATION_TYPE})
		settings.save(ignore_permissions=True)


def notify_transition(task, to_status, reason=None):
	"""Tell the people waiting on this move. The Created → Assigned move is covered by
	Frappe's own assignment notification, so it isn't repeated here."""
	assignees = task_assignees(task.name)
	owner = [task.project_owner] if task.project_owner else []
	customer = frappe.db.get_value("Project", task.project, "customer") if task.project else None
	client = frappe.db.get_value("Customer", customer, "customer_name") if customer else "The client"
	me = get_fullname(frappe.session.user)

	if to_status == "Submitted for Review":
		send(owner, task, message("{who} submitted {task} for your review", who=me, task=task.subject))
	elif to_status == "Owner Rejected":
		send(assignees, task, message("{who} sent back {task}", who=me, task=task.subject), detail=reason)
	elif to_status == "UAT Queued":
		send(assignees, task, message("{who} approved {task} and sent it to {client}", who=me, task=task.subject, client=client))
		send(
			client_users(customer),
			task,
			message("{task} is ready for your review", task=task.subject),
			path=f"{APP_PATH}/uat?task={task.name}",
		)
	elif to_status == "Client Approved":
		send(assignees + owner, task, message("{client} approved {task}", client=client, task=task.subject))
	elif to_status == "Client Rejected":
		send(assignees + owner, task, message("{client} requested changes on {task}", client=client, task=task.subject), detail=reason)
	elif to_status == "Closed":
		send(assignees, task, message("{who} closed {task}", who=me, task=task.subject))


def notify_comment(task, content):
	previous = frappe.get_all(
		"Comment",
		filters={"reference_doctype": "Task", "reference_name": task.name, "comment_type": "Comment"},
		pluck="comment_email",
	)
	participants = task_assignees(task.name) + [task.project_owner] + previous
	send(
		participants,
		task,
		message("{who} commented on {task}", who=get_fullname(frappe.session.user), task=task.subject),
		detail=strip_html(content),
	)


def notify_clarification(task, text, resolved=False, requested_by=None):
	me = get_fullname(frappe.session.user)
	people = task_assignees(task.name) + [task.project_owner]
	if resolved:
		send(people + [requested_by], task, message("{who} answered the clarification on {task}", who=me, task=task.subject), detail=text)
	else:
		send(people, task, message("{who} needs clarification on {task}", who=me, task=task.subject), detail=text)


def send_daily_digest():
	"""Morning summary of each person's due-today and overdue open tasks."""
	if not frappe.get_cached_doc("OB Projects Settings").daily_digest:
		return
	todos = frappe.get_all(
		"ToDo",
		filters={"reference_type": "Task", "status": "Open", "allocated_to": ["is", "set"]},
		fields=["reference_name", "allocated_to"],
	)
	now = today()
	tasks = {
		row.name: row
		for row in frappe.get_all(
			"Task",
			filters={"name": ["in", list({todo.reference_name for todo in todos})], "cycle_status": ["not in", DONE_STATUSES], "exp_end_date": ["is", "set"]},
			fields=["name", "exp_end_date"],
		)
	}
	counts = {}
	for todo in todos or []:
		task = tasks.get(todo.reference_name)
		if not task:
			continue
		due = str(task.exp_end_date)[:10]
		tally = counts.setdefault(todo.allocated_to, {"today": 0, "overdue": 0})
		if due == now:
			tally["today"] += 1
		elif due < now:
			tally["overdue"] += 1

	from ob_projects.api.meetings import meetings_today

	calls = meetings_today(list({todo.allocated_to for todo in todos or []} | _people_with_blocks(now)), now)
	for user in set(counts) | set(calls):
		tally = counts.get(user, {"today": 0, "overdue": 0})
		mine = calls.get(user, [])
		if not (tally["today"] or tally["overdue"] or mine) or not is_notifications_enabled(user):
			continue
		parts = []
		if tally["today"]:
			parts.append(f"<strong>{tally['today']}</strong> due today")
		if tally["overdue"]:
			parts.append(f"<strong>{tally['overdue']}</strong> overdue")
		if mine:
			first = mine[0]
			parts.append(
				f"<strong>{len(mine)}</strong> {'call' if len(mine) == 1 else 'calls'}, first at "
				f"{str(first.from_time)[11:16]} (<a href=\"{first.meet_link}\">join</a>)"
			)
		enqueue_create_notification(
			[user],
			{
				"type": NOTIFICATION_TYPE,
				"subject": f"{'Your tasks this morning' if tally['today'] or tally['overdue'] else 'Your day'}: {' and '.join(parts)}",
				# Calls are on the day's timeline; tasks on the task list.
				"link": get_url(f"{APP_PATH}/{'my-day' if mine else 'my-tasks'}"),
			},
		)


def _people_with_blocks(day):
	return set(frappe.get_all("OB Time Entry", filters={"entry_date": day, "meet_link": ["is", "set"]}, pluck="user"))


def send(users, task, subject, detail=None, path=None):
	actor = frappe.session.user
	recipients = sorted({user for user in users if user and user != actor and is_notifications_enabled(user)})
	if not recipients:
		return
	enqueue_create_notification(
		recipients,
		{
			"type": NOTIFICATION_TYPE,
			"document_type": "Task",
			"document_name": task.name,
			"subject": subject,
			"email_content": f"<p>{escape_html(detail[:500])}</p>" if detail else None,
			"from_user": actor,
			"link": get_url(path or f"{APP_PATH}/?task={task.name}"),
		},
	)


def message(template, **values):
	"""Notification subjects are HTML (Desk renders them), so every value is escaped."""
	return template.format(**{key: f"<strong>{escape_html(str(value))}</strong>" for key, value in values.items()})


def task_assignees(task_name):
	return frappe.get_all(
		"ToDo",
		filters={"reference_type": "Task", "reference_name": task_name, "status": "Open"},
		pluck="allocated_to",
	)


def client_users(customer):
	if not customer:
		return []
	contacts = frappe.get_all(
		"Dynamic Link",
		filters={"parenttype": "Contact", "link_doctype": "Customer", "link_name": customer},
		pluck="parent",
	)
	emails = frappe.get_all("Contact Email", filters={"parenttype": "Contact", "parent": ["in", contacts or [""]]}, pluck="email_id")
	return frappe.get_all(
		"User", filters={"name": ["in", emails or [""]], "user_type": "Website User", "enabled": 1}, pluck="name"
	)
