def get_custom_fields():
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
				"fieldname": "planned_date",
				"label": "Planned Date",
				"fieldtype": "Date",
				"insert_after": "needs_clarification",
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
				"fieldtype": "Select",
				"options": (
					"Bug\nPrint Format\nReport\nWorkflow Customization\n"
					"Integration\nNew Feature\nTraining"
				),
				"insert_after": "context_record",
				"in_standard_filter": 1,
			},
			{
				"fieldname": "checklist_items",
				"label": "Checklist",
				"fieldtype": "Table",
				"options": "Task Checklist Item",
				"insert_after": "task_type",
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
	}
