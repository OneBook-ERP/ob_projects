import frappe


def execute():
	"""Hand the tasks already in flight their project's team.

	`Task.ob_team` is fetched from the project when a task is saved, so the work
	that existed before teams did had none — and the moment anyone scoped a board
	to a team, it went missing from it.
	"""
	frappe.db.sql(
		"""
		UPDATE `tabTask` task
		JOIN `tabProject` project ON project.name = task.project
		SET task.ob_team = project.ob_team
		WHERE ifnull(task.ob_team, '') = '' AND ifnull(project.ob_team, '') != ''
		"""
	)
