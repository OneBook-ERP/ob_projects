import frappe
from frappe import _
from frappe.utils import flt, getdate, today

from ob_projects.api.access import assert_internal, is_system_manager
from ob_projects.api.boards import attach_project_rollups
from ob_projects.api.client_access import grant_client_access
from ob_projects.api.concurrency import retry_on_conflict
from ob_projects.api.lifecycle import settle_for_short_flow


@frappe.whitelist(methods=["POST"])
def create_project(
	project_name,
	customer,
	project_owner=None,
	delivery_stage=None,
	expected_end_date=None,
	estimated_hours=None,
	ob_team=None,
	engagement=None,
):
	assert_internal()
	if not frappe.has_permission("Project", "create"):
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	project_name = (project_name or "").strip()
	if not project_name:
		frappe.throw(_("Give the project a name."))
	if not customer and (engagement or "Client Project") == "Client Project":
		frappe.throw(_("Pick the client this project is for, or make it an internal project."))

	project = frappe.get_doc(
		doctype="Project",
		project_name=project_name,
		customer=customer,
		project_owner=project_owner or frappe.session.user,
		delivery_stage=delivery_stage or "Onboarding",
		expected_end_date=expected_end_date or None,
		estimated_hours=flt(estimated_hours) or 0,
		ob_team=ob_team or None,
		# Work without a client is ours: it is started and finished, not signed off.
		engagement=engagement or ("Client Project" if customer else "Internal"),
	).insert()
	return project.as_dict(no_default_fields=False)


@frappe.whitelist(methods=["POST"])
def create_client(customer_name, short_name=None, contact_name=None, contact_email=None, invite=False):
	assert_internal()
	if not frappe.has_permission("Customer", "create"):
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	customer_name = (customer_name or "").strip()
	if not customer_name:
		frappe.throw(_("Give the client a name."))

	customer = frappe.get_doc(
		doctype="Customer",
		customer_name=customer_name,
		customer_type="Company",
		short_name=(short_name or "").strip() or None,
	).insert()

	access = None
	if (contact_email or "").strip():
		access = grant_client_access(
			customer.name, contact_email, contact_name, create_login=bool(frappe.parse_json(invite))
		)

	return {
		"name": customer.name,
		"customer_name": customer.customer_name,
		"short_name": customer.short_name,
		"access": access,
	}


@frappe.whitelist(methods=["POST"])
@retry_on_conflict
def set_delivery_stage(project, delivery_stage):
	assert_internal()
	doc = frappe.get_doc("Project", project)
	if not frappe.has_permission("Project", "write", doc):
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	stages = frappe.get_meta("Project").get_field("delivery_stage").options.split("\n")
	if delivery_stage not in stages:
		frappe.throw(_("{0} isn't a delivery stage.").format(delivery_stage))
	doc.delivery_stage = delivery_stage
	doc.save()
	return doc.delivery_stage


ENGAGEMENTS = ("Client Project", "Internal")


@frappe.whitelist(methods=["POST"])
@retry_on_conflict
def set_engagement(project, engagement):
	"""Make a project internal or client work. Going internal moves tasks out of
	review and UAT (lifecycle.settle_for_short_flow), since those stages end there."""
	assert_internal()
	doc = frappe.get_doc("Project", project)
	if not (is_system_manager() or doc.project_owner == frappe.session.user):
		frappe.throw(_("Only the project owner or a System Manager can change this."), frappe.PermissionError)
	if engagement not in ENGAGEMENTS:
		frappe.throw(_("{0} isn't an engagement.").format(engagement))
	if engagement == "Client Project" and not doc.customer:
		frappe.throw(_("Pick the client first: client work goes through their sign-off."))

	doc.engagement = engagement
	doc.save()
	moved = settle_for_short_flow(doc.name) if engagement == "Internal" else []
	return {"engagement": doc.engagement, "moved": moved}


# A client is as far along as its furthest project still running.
CLIENT_STAGES = [
	("in_delivery", {"In Delivery"}),
	("in_uat", {"UAT", "Go-Live"}),
	("onboarding", {"Onboarding", "Kickoff"}),
]


@frappe.whitelist()
def get_projects(team=None):
	"""Every project this person may see, with its progress and how it is going."""
	assert_internal()
	filters = [["status", "!=", "Cancelled"]]
	if team:
		filters.append(["ob_team", "=", team])
	# get_list (not get_all) so User Permissions on Project are respected.
	projects = frappe.get_list(
		"Project",
		filters=filters,
		fields=[
			"name",
			"project_name",
			"customer",
			"status",
			"delivery_stage",
			"engagement",
			"ob_team",
			"project_owner",
			"expected_end_date",
			"estimated_hours",
		],
		order_by="modified desc",
	)
	attach_project_rollups(projects)
	for project in projects:
		project.health = project_health(project)
	return projects


def project_health(project):
	"""The one thing most worth knowing about a project, worst first."""
	if project.delivery_stage == "Closed" or project.status == "Completed":
		return "closed"
	if project.expected_end_date and getdate(project.expected_end_date) < getdate(today()):
		return "overdue"
	if project.estimated_hours and project.logged_hours > project.estimated_hours:
		return "over_budget"
	if project.task_bounced:
		return "sent_back"
	if project.task_in_client:
		return "with_client"
	if not project.task_total:
		return "not_started"
	return "on_track"


@frappe.whitelist()
def get_clients(team=None):
	"""Every client with a status worked out from its projects."""
	assert_internal()
	customers = frappe.get_list(
		"Customer",
		fields=["name", "customer_name", "short_name", "disabled"],
		order_by="customer_name asc",
		limit=500,
	)
	projects = get_projects(team)
	by_customer = {}
	for project in projects:
		by_customer.setdefault(project.customer, []).append(project)
	if team:
		# A team sees its own clients, plus the ones with no project yet to file.
		with_projects = set(frappe.get_all("Project", filters={"status": ["!=", "Cancelled"]}, pluck="customer"))
		customers = [row for row in customers if row.name in by_customer or row.name not in with_projects]
	return [client_summary(row, by_customer.get(row.name, [])) for row in customers]


def client_summary(customer, projects):
	running = [project for project in projects if project.health != "closed"]
	go_lives = sorted(project.expected_end_date for project in running if project.expected_end_date)
	return {
		**customer,
		"status": client_status(customer, projects, running),
		"projects": [
			{"name": p.name, "project_name": p.project_name, "delivery_stage": p.delivery_stage, "health": p.health}
			for p in projects
		],
		"projects_running": len(running),
		"tasks_open": sum(p.task_total - p.task_done for p in running),
		"tasks_with_client": sum(p.task_in_client for p in running),
		"projects_overdue": sum(p.health == "overdue" for p in running),
		"next_go_live": go_lives[0] if go_lives else None,
		"owners": list({p.project_owner: p.owner_info for p in running if p.owner_info}.values()),
	}


def client_status(customer, projects, running):
	if customer.disabled:
		return "disabled"
	if not projects:
		return "new"
	if not running:
		return "completed"
	stages = {project.delivery_stage for project in running}
	return next((key for key, members in CLIENT_STAGES if stages & members), "onboarding")
