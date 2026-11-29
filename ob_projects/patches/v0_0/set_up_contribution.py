import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

from ob_projects.custom_fields import get_custom_fields

# Agreed on #9: rollout and support work is Implementation, marketing is not
# delivery at all, everything else (and untyped work) is Development.
IMPLEMENTATION = {"Workshop", "Testing", "User Training", "Support"}
NOT_COUNTED = {"Paid Campaign", "Partner", "SEO", "Content", "Outbound Sequence", "Social Post", "Event"}


def execute():
	# Patches run before after_migrate adds the fields this one fills.
	create_custom_fields(get_custom_fields(), update=True)
	settings = frappe.get_single("OB Projects Settings")
	if not (settings.sales_weight or settings.development_weight or settings.implementation_weight):
		for field, value in (("sales_weight", 30), ("development_weight", 50), ("implementation_weight", 20)):
			frappe.db.set_single_value("OB Projects Settings", field, value)

	for name in frappe.get_all("Task Type", pluck="name"):
		role = "Implementation" if name in IMPLEMENTATION else "Not counted" if name in NOT_COUNTED else "Development"
		frappe.db.set_value("Task Type", name, "ob_role", role, update_modified=False)

	if not frappe.db.has_column("Project", "ob_deal"):
		return
	# Every customer came from a deal; a project's deal is its customer's.
	for project, deal in frappe.db.sql(
		"""
		select project.name, customer.crm_deal
		from `tabProject` project
		join `tabCustomer` customer on customer.name = project.customer
		where ifnull(project.ob_deal, '') = '' and ifnull(customer.crm_deal, '') != ''
		"""
	):
		frappe.db.set_value("Project", project, "ob_deal", deal, update_modified=False)
