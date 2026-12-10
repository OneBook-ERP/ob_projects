import frappe


def get_custom_fields():
	fields = _fields()
	# The deal link needs Frappe CRM; a site without it simply has no Sales credit.
	if not frappe.db.exists("DocType", "CRM Deal"):
		fields["Project"] = [field for field in fields["Project"] if field["fieldname"] != "ob_deal"]
	return fields


def _fields():
	return {
		"Task": [
			{
				"fieldname": "project_owner",
				"label": "Project Owner",
				"fieldtype": "Link",
				"options": "User",
				"insert_after": "description",
				"fetch_from": "project.project_owner",
				"read_only": 1,
				"ignore_user_permissions": 1,
			},
			{
				"fieldname": "cycle_status",
				"label": "Cycle Status",
				"fieldtype": "Select",
				"options": (
					"Created\nAssigned\nIn Progress\nSubmitted for Review\n"
					"Owner Review\nOwner Rejected\nUAT Queued\nClient Review\n"
					"Client Rejected\nClient Approved\nClosed"
				),
				"default": "Created",
				"insert_after": "project_owner",
				"in_standard_filter": 1,
			},
			{
				"fieldname": "bounce_count",
				"label": "Bounce Count",
				"fieldtype": "Int",
				"default": "0",
				"read_only": 1,
				"insert_after": "cycle_status",
			},
			{
				"fieldname": "last_rejection_reason",
				"label": "Last Rejection Reason",
				"fieldtype": "Small Text",
				"read_only": 1,
				"insert_after": "bounce_count",
			},
			{
				"fieldname": "last_rejection_by",
				"label": "Last Rejection By",
				"fieldtype": "Link",
				"options": "User",
				"read_only": 1,
				"insert_after": "last_rejection_reason",
				"ignore_user_permissions": 1,
			},
			{
				"fieldname": "needs_clarification",
				"label": "Needs Clarification",
				"fieldtype": "Check",
				"default": "0",
				"read_only": 1,
				"insert_after": "last_rejection_by",
			},
			{
				"fieldname": "clarification_question",
				"label": "Clarification Question",
				"fieldtype": "Small Text",
				"read_only": 1,
				"insert_after": "needs_clarification",
				"depends_on": "needs_clarification",
			},
			{
				"fieldname": "clarification_requested_by",
				"label": "Clarification Requested By",
				"fieldtype": "Link",
				"options": "User",
				"read_only": 1,
				"insert_after": "clarification_question",
				"depends_on": "needs_clarification",
				"ignore_user_permissions": 1,
			},
			{
				"fieldname": "planned_date",
				"label": "Planned Date",
				"fieldtype": "Date",
				"insert_after": "clarification_requested_by",
			},
			{
				"fieldname": "planned_start",
				"label": "Planned Start",
				"fieldtype": "Datetime",
				"insert_after": "planned_date",
			},
			{
				"fieldname": "planned_end",
				"label": "Planned End",
				"fieldtype": "Datetime",
				"insert_after": "planned_start",
			},
			{
				"fieldname": "context_module",
				"label": "Context Module",
				"fieldtype": "Link",
				"options": "Module Def",
				"insert_after": "planned_end",
			},
			{
				"fieldname": "context_doctype",
				"label": "Context DocType",
				"fieldtype": "Link",
				"options": "DocType",
				"insert_after": "context_module",
			},
			{
				"fieldname": "context_record",
				"label": "Context Record",
				"fieldtype": "Dynamic Link",
				"options": "context_doctype",
				"insert_after": "context_doctype",
			},
			{
				"fieldname": "task_type",
				"label": "Task Type",
				"fieldtype": "Link",
				"options": "Task Type",
				"insert_after": "context_record",
				"in_standard_filter": 1,
			},
			{
				"fieldname": "task_size",
				"label": "Task Size",
				"fieldtype": "Link",
				"options": "Task Size",
				"insert_after": "task_type",
				"in_standard_filter": 1,
			},
			{
				"fieldname": "ob_team",
				"label": "Team",
				"fieldtype": "Link",
				"options": "OB Team",
				"insert_after": "task_size",
				"fetch_from": "project.ob_team",
				"fetch_if_empty": 1,
				"in_standard_filter": 1,
			},
			{
				# What kind of ERP work it is — configuration, customisation, integration —
				# as opposed to task_type, which says why it exists and drives the flow.
				"fieldname": "ob_work_nature",
				"label": "Nature of Work",
				"fieldtype": "Link",
				"options": "OB Work Nature",
				"insert_after": "task_type",
				"in_standard_filter": 1,
			},
			{
				"fieldname": "ob_module",
				"label": "Module",
				"fieldtype": "Link",
				"options": "OB Project Module",
				"insert_after": "task_size",
				"in_standard_filter": 1,
			},
			{
				# Where its code goes, and so where its GitHub issue opens: one of the project's repositories.
				"fieldname": "ob_repository",
				"label": "Repository",
				"fieldtype": "Data",
				"insert_after": "ob_module",
				"description": "owner/name — one of the project's repositories",
			},
			{
				"fieldname": "ob_activity_type",
				"label": "Activity Type",
				"fieldtype": "Link",
				"options": "Activity Type",
				"insert_after": "ob_module",
				"description": "Overrides the activity this task is logged as on a timesheet",
			},
			{
				"fieldname": "ob_review_for",
				"label": "Review For",
				"fieldtype": "Link",
				"options": "Task",
				"read_only": 1,
				"insert_after": "ob_activity_type",
			},
			{
				"fieldname": "checklist_items",
				"label": "Checklist",
				"fieldtype": "Table",
				"options": "Task Checklist Item",
				"insert_after": "ob_review_for",
			},
		],
		"Project": [
			{
				"fieldname": "delivery_stage",
				"label": "Delivery Stage",
				"fieldtype": "Select",
				"options": "Onboarding\nKickoff\nIn Delivery\nUAT\nGo-Live\nClosed",
				"default": "Onboarding",
				"insert_after": "project_name",
				"in_standard_filter": 1,
			},
			{
				"fieldname": "project_owner",
				"label": "Project Owner",
				"fieldtype": "Link",
				"options": "User",
				"insert_after": "delivery_stage",
				"ignore_user_permissions": 1,
			},
			{
				"fieldname": "ob_team",
				"label": "Team",
				"fieldtype": "Link",
				"options": "OB Team",
				"insert_after": "project_owner",
				"in_standard_filter": 1,
			},
			{
				"fieldname": "engagement",
				"label": "Engagement",
				"fieldtype": "Select",
				"options": "Client Project\nInternal",
				"default": "Client Project",
				"insert_after": "ob_team",
				"description": "Client work goes through review, UAT and sign-off. Internal work is started and finished.",
			},
			{
				"fieldname": "estimated_hours",
				"label": "Estimated Effort (Hours)",
				"fieldtype": "Float",
				"insert_after": "project_owner",
				"description": "What the team plans the work at",
			},
			{
				"fieldname": "billing_type",
				"label": "Billing",
				"fieldtype": "Select",
				"options": "Fixed Price\nTime and Materials",
				"default": "Fixed Price",
				"insert_after": "estimated_hours",
			},
			{
				"fieldname": "agreed_hours",
				"label": "Agreed Hours",
				"fieldtype": "Float",
				"insert_after": "billing_type",
				"description": "The hours the price was agreed for",
			},
			{
				"fieldname": "contract_value",
				"label": "Contract Value",
				"fieldtype": "Currency",
				"options": "currency",
				"insert_after": "agreed_hours",
				"description": "What the client agreed to pay for the whole project",
			},
			{
				"fieldname": "ob_repositories",
				"label": "Repositories",
				"fieldtype": "Table",
				"options": "OB Project Repository",
				"insert_after": "contract_value",
				"description": "GitHub repositories whose commits show on this project",
			},
			{
				"fieldname": "ob_contribution_section",
				"label": "Contribution",
				"fieldtype": "Section Break",
				"insert_after": "ob_repositories",
				"collapsible": 1,
			},
			{
				# Sales credit goes to this deal's owner, and its implementation fee is the value shared.
				"fieldname": "ob_deal",
				"label": "CRM Deal",
				"fieldtype": "Link",
				"options": "CRM Deal",
				"insert_after": "ob_contribution_section",
				"ignore_user_permissions": 1,
			},
			{
				"fieldname": "ob_sales_weight",
				"label": "Sales Weight",
				"fieldtype": "Percent",
				"insert_after": "ob_deal",
				"description": "Empty to use the split in Settings",
			},
			{
				"fieldname": "ob_development_weight",
				"label": "Development Weight",
				"fieldtype": "Percent",
				"insert_after": "ob_sales_weight",
			},
			{
				"fieldname": "ob_implementation_weight",
				"label": "Implementation Weight",
				"fieldtype": "Percent",
				"insert_after": "ob_development_weight",
			},
		],
		"Task Type": [
			{
				# Whose share an hour on this kind of task earns. Untyped work counts as Development.
				"fieldname": "ob_role",
				"label": "Contribution Role",
				"fieldtype": "Select",
				"options": "Development\nImplementation\nNot counted",
				"default": "Development",
				"insert_after": "description",
			},
		],
		"Employee": [
			{
				# Matches commits to people; their commit email is tried when this is empty.
				"fieldname": "github_username",
				"label": "GitHub Username",
				"fieldtype": "Data",
				"insert_after": "user_id",
			},
		],
		"Customer": [
			{
				"fieldname": "short_name",
				"label": "Short Name",
				"fieldtype": "Data",
				"insert_after": "customer_name",
			},
		],
		"File": [
			{
				# What a document is, for the project's Docs tab. Blank until someone files it.
				"fieldname": "ob_doc_category",
				"label": "Document Category",
				"fieldtype": "Select",
				"options": "\nSoW\nSpec\nDesign\nSign-off\nMeeting notes\nOther",
				"insert_after": "is_private",
				"in_standard_filter": 1,
			},
		],
		"Timesheet": [
			{
				# Submitted by the noon job for someone who had not: still real hours,
				# but not a day they kept, so streaks leave it out.
				"fieldname": "ob_auto_submitted",
				"label": "Submitted Automatically",
				"fieldtype": "Check",
				"insert_after": "user",
				"read_only": 1,
				"in_standard_filter": 1,
			},
		],
	}
