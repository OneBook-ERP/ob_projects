"""Who earned what share of each project, by role — the way a deal is credited
across the people who won it, built it and rolled it out.

A project's value is its deal's implementation fee (failing that, the project's
contract value). It splits by weight into Sales, Development and Implementation:
Sales goes to the deal's owner in the month the deal was won; Development and
Implementation go to the people whose submitted hours went into that kind of
task, in proportion to those hours, in the months they were worked. What was
actually received — paid invoices on the project — follows the same shares.

Shares are worked out on the hours to date, so a month's figures settle as the
project goes on. System Managers only: this is the basis for appraisals.
"""

import frappe
from frappe import _
from frappe.utils import date_diff, flt, getdate

from ob_projects.api.access import assert_internal, is_system_manager
from ob_projects.api.cards import users_info

ROLES = ("Sales", "Development", "Implementation")
WEIGHT_FIELDS = {"Sales": "sales_weight", "Development": "development_weight", "Implementation": "implementation_weight"}
DEFAULT_ROLE = "Development"


@frappe.whitelist()
def get_contribution_report(start, end):
	assert_internal()
	if not is_system_manager():
		frappe.throw(_("Contribution is for System Managers."), frappe.PermissionError)
	start, end = getdate(start), getdate(end)

	projects = _projects()
	hours = _role_hours([project.name for project in projects])
	people, missing = {}, []
	for project in projects:
		lines = _project_lines(project, hours.get(project.name, {}), start, end)
		if not lines:
			continue
		if project.engagement == "Internal":
			# Internal work has no client value to share; it is not a gap to fill.
			pass
		elif not project.value:
			missing.append({"project": project.name, "project_name": project.project_name, "reason": "no_value"})
		elif not project.deal_owner:
			missing.append({"project": project.name, "project_name": project.project_name, "reason": "no_deal"})
		for user, line in lines:
			_credit(people, user, line)

	info = users_info(list(people))
	kpis = _kpis(list(people), start, end)
	rows = []
	for user, person in people.items():
		person["lines"].sort(key=lambda line: -line["contribution"])
		rows.append(
			{
				**info.get(user, {"user": user, "full_name": user}),
				**{key: round(value, 2) for key, value in person["totals"].items()},
				"roles": sorted(person["roles"], key=ROLES.index),
				"lines": person["lines"],
				"kpis": kpis.get(user, {}),
			}
		)
	rows.sort(key=lambda row: -row["contribution"])
	return {
		"people": rows,
		"missing": sorted(missing, key=lambda row: row["project_name"] or ""),
		"weights": default_weights(),
	}


@frappe.whitelist(methods=["POST"])
def save_contribution_weights(sales_weight, development_weight, implementation_weight):
	from ob_projects.api.settings import _assert_can_manage, get_workspace_settings

	_assert_can_manage()
	weights = {"Sales": flt(sales_weight), "Development": flt(development_weight), "Implementation": flt(implementation_weight)}
	_assert_adds_up(weights)
	for role, field in WEIGHT_FIELDS.items():
		frappe.db.set_single_value("OB Projects Settings", field, weights[role])
	frappe.clear_document_cache("OB Projects Settings", "OB Projects Settings")
	return get_workspace_settings()


def validate_project_weights(doc, method=None):
	weights = {role: flt(doc.get(f"ob_{field}")) for role, field in WEIGHT_FIELDS.items()}
	if sum(weights.values()):
		_assert_adds_up(weights)


def _assert_adds_up(weights):
	if any(value < 0 for value in weights.values()) or round(sum(weights.values()), 2) != 100:
		frappe.throw(
			_("Sales, Development and Implementation must add up to 100%. They add up to {0}%.").format(
				round(sum(weights.values()), 2)
			)
		)


def default_weights():
	settings = frappe.get_cached_doc("OB Projects Settings")
	return {role: flt(settings.get(field)) for role, field in WEIGHT_FIELDS.items()}


def task_type_roles():
	return dict(frappe.get_all("Task Type", fields=["name", "ob_role"], as_list=True))


def _projects():
	has_deal = frappe.db.has_column("Project", "ob_deal")
	fields = [
		"name",
		"project_name",
		"customer",
		"contract_value",
		"delivery_stage",
		"engagement",
		"ob_sales_weight",
		"ob_development_weight",
		"ob_implementation_weight",
	] + (["ob_deal"] if has_deal else [])
	projects = frappe.get_all("Project", filters={"status": ["!=", "Cancelled"]}, fields=fields)
	deals = _deals([project.get("ob_deal") for project in projects if project.get("ob_deal")])
	received = _received([project.name for project in projects])
	defaults = default_weights()
	for project in projects:
		deal = deals.get(project.get("ob_deal")) or {}
		# The implementation budget agreed in the deal; the project's own figure if the deal has none.
		project.value = flt(deal.get("implementation_fee")) or flt(project.contract_value)
		project.received = received.get(project.name, 0)
		project.deal_owner = deal.get("deal_owner")
		project.won_on = deal.get("won_on")
		own = {role: flt(project.get(f"ob_{field}")) for role, field in WEIGHT_FIELDS.items()}
		# An empty Percent reads as 0, so a project has its own split only when it set one.
		project.weights = own if sum(own.values()) else defaults
	return projects


def _deals(names):
	if not names or not frappe.db.exists("DocType", "CRM Deal"):
		return {}
	rows = frappe.get_all(
		"CRM Deal",
		filters={"name": ["in", names], "status": "Won"},
		fields=["name", "deal_owner", "implementation_fee", "closed_date", "modified"],
	)
	# A won deal without a closing date was won when it was last touched.
	return {row.name: {**row, "won_on": getdate(row.closed_date or row.modified)} for row in rows}


def _received(projects):
	"""Money in on each project: paid part of its submitted invoices.

	The outstanding amount is in the invoice's currency, so it is brought to the
	company's by the invoice's own rate, as the grand total already is.
	"""
	if not projects:
		return {}
	return {
		project: flt(paid)
		for project, paid in frappe.db.sql(
			"""
			select project, sum(base_grand_total - outstanding_amount * ifnull(conversion_rate, 1))
			from `tabSales Invoice`
			where docstatus = 1 and project in %(projects)s
			group by project
			""",
			{"projects": projects},
		)
	}


def _role_hours(projects):
	"""{project: {role: {user: {month_or_all: hours}}}} from submitted timesheets."""
	if not projects:
		return {}
	roles = task_type_roles()
	hours = {}
	for project, user, day, task_type, spent in frappe.db.sql(
		"""
		select detail.project, sheet.user, sheet.start_date, task.task_type, sum(detail.hours)
		from `tabTimesheet Detail` detail
		join `tabTimesheet` sheet on sheet.name = detail.parent
		left join `tabTask` task on task.name = detail.task
		where sheet.docstatus = 1 and detail.project in %(projects)s and ifnull(sheet.user, '') != ''
		group by detail.project, sheet.user, sheet.start_date, task.task_type
		""",
		{"projects": projects},
	):
		role = roles.get(task_type) or DEFAULT_ROLE
		if role not in ROLES:
			continue
		hours.setdefault(project, {}).setdefault(role, []).append((user, getdate(day), flt(spent)))
	return hours


def _project_lines(project, role_hours, start, end):
	"""(user, line) for everything this project earned someone inside the period."""
	lines = []
	if project.deal_owner and project.won_on and start <= project.won_on <= end:
		lines.append((project.deal_owner, _line(project, "Sales", 1.0, None)))
	for role in ("Development", "Implementation"):
		entries = role_hours.get(role) or []
		total = sum(spent for _user, _day, spent in entries)
		if not total:
			continue
		in_period = {}
		for user, day, spent in entries:
			if start <= day <= end:
				in_period[user] = in_period.get(user, 0) + spent
		for user, spent in in_period.items():
			lines.append((user, _line(project, role, spent / total, spent)))
	return lines


def _line(project, role, share, hours):
	pool = project.value * project.weights[role] / 100
	received_pool = project.received * project.weights[role] / 100
	return {
		"project": project.name,
		"project_name": project.project_name,
		"role": role,
		"weight": project.weights[role],
		"hours": round(hours, 2) if hours is not None else None,
		"share_pct": round(share * 100, 1),
		"project_value": project.value,
		"contribution": round(pool * share, 2),
		"received": round(received_pool * share, 2),
	}


def _credit(people, user, line):
	person = people.setdefault(
		user, {"roles": set(), "lines": [], "totals": {"contribution": 0.0, "received": 0.0, "hours": 0.0}}
	)
	person["roles"].add(line["role"])
	person["lines"].append(line)
	person["totals"]["contribution"] += line["contribution"]
	person["totals"]["received"] += line["received"]
	person["totals"]["hours"] += line["hours"] or 0


def _kpis(users, start, end):
	"""What each role is measured on, inside the period."""
	if not users:
		return {}
	kpis = {user: {} for user in users}
	for user, figures in _sales_kpis(users, start, end).items():
		kpis[user]["sales"] = figures
	for user, figures in _delivery_kpis(users, start, end).items():
		kpis[user]["delivery"] = figures
	return kpis


def _sales_kpis(users, start, end):
	if not frappe.db.exists("DocType", "CRM Deal"):
		return {}
	deals = frappe.get_all(
		"CRM Deal",
		filters={"deal_owner": ["in", users], "status": "Won"},
		fields=["deal_owner", "implementation_fee", "deal_value", "closed_date", "modified", "creation", "lead"],
	)
	leads = dict(
		frappe.get_all(
			"CRM Lead", filters={"name": ["in", [deal.lead for deal in deals if deal.lead] or [""]]}, fields=["name", "creation"], as_list=True
		)
	)
	figures = {}
	for deal in deals:
		won_on = getdate(deal.closed_date or deal.modified)
		if not start <= won_on <= end:
			continue
		# Lead to win: from the lead if the deal came from one, else from the deal itself.
		began = getdate(leads.get(deal.lead) or deal.creation)
		mine = figures.setdefault(deal.deal_owner, {"deals_won": 0, "won_value": 0.0, "days": []})
		mine["deals_won"] += 1
		mine["won_value"] += flt(deal.implementation_fee) or flt(deal.deal_value)
		mine["days"].append(max(0, date_diff(won_on, began)))
	for mine in figures.values():
		days = mine.pop("days")
		mine["avg_days_to_win"] = round(sum(days) / len(days), 1) if days else None
	return figures


def _delivery_kpis(users, start, end):
	"""Tasks each person closed in the period: on time, and how often they came back."""
	rows = frappe.db.sql(
		"""
		select todo.allocated_to, task.name, task.exp_end_date, task.bounce_count, max(log.timestamp) as done_on,
			(select count(*) from `tabTask Cycle Log` rejected
				where rejected.task = task.name and rejected.to_status = 'Client Rejected') as client_rejections
		from `tabTask` task
		join `tabToDo` todo on todo.reference_type = 'Task' and todo.reference_name = task.name
		join `tabTask Cycle Log` log on log.task = task.name and log.to_status in ('Client Approved', 'Closed')
		where todo.allocated_to in %(users)s and task.cycle_status in ('Client Approved', 'Closed')
			and ifnull(task.ob_review_for, '') = ''
		group by todo.allocated_to, task.name
		""",
		{"users": users},
		as_dict=True,
	)
	figures = {}
	for row in rows:
		done_on = getdate(row.done_on)
		if not start <= done_on <= end:
			continue
		mine = figures.setdefault(
			row.allocated_to, {"tasks_done": 0, "on_time": 0, "dated": 0, "sent_back": 0, "client_rejections": 0}
		)
		mine["tasks_done"] += 1
		mine["sent_back"] += row.bounce_count or 0
		mine["client_rejections"] += row.client_rejections or 0
		if row.exp_end_date:
			mine["dated"] += 1
			mine["on_time"] += done_on <= getdate(row.exp_end_date)
	for mine in figures.values():
		dated = mine.pop("dated")
		mine["on_time_pct"] = round(mine.pop("on_time") / dated * 100, 1) if dated else None
	return figures
