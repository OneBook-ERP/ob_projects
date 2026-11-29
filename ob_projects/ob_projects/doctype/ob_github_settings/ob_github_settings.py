from frappe.model.document import Document


class OBGitHubSettings(Document):
	"""The GitHub App this site created for itself, and where it is installed.
	Filled by the connect flow in api/github.py, never typed in."""
