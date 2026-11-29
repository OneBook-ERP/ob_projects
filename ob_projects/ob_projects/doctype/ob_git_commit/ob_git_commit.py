from frappe.model.document import Document


class OBGitCommit(Document):
	"""One commit on a repository linked to a project, written by the GitHub
	webhook or a history sync. Never edited by hand."""
