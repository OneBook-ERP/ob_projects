import frappe


def sync_expected_time(doc, method=None):
	"""Keep ERPNext's own expected time in step with the task's size."""
	size = doc.get("task_size")
	if size and doc.has_value_changed("task_size"):
		minutes = frappe.db.get_value("Task Size", size, "minutes")
		if minutes:
			doc.expected_time = round(minutes / 60, 2)


def spread_team_to_tasks(doc, method=None):
	"""Give a project's tasks its team when the project's team changes.

	`Task.ob_team` is fetched from the project, but only while the task is being
	saved — a project that joins a team later would leave every task it already
	has behind, and those tasks then disappear from that team's boards. Tasks
	that were moved to another team on purpose are left alone.
	"""
	if not doc.has_value_changed("ob_team"):
		return
	before = doc.get_doc_before_save()
	was = (before.ob_team if before else None) or ""
	frappe.db.sql(
		"""
		UPDATE `tabTask`
		SET ob_team = %(team)s
		WHERE project = %(project)s AND ifnull(ob_team, '') IN ('', %(was)s)
		""",
		{"team": doc.ob_team or None, "project": doc.name, "was": was},
	)
