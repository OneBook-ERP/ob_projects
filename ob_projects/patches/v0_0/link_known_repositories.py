import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

from ob_projects.custom_fields import get_custom_fields

ORG = "OneBook-ERP"
# Agreed on #7: repositories matched to projects by name. Projects that already
# list repositories are left as they are, so editing them later sticks.
KNOWN = {
	"PROJ-0001": ["furniturestreet_erp", "fs-mobile-pos"],
	"PROJ-0002": ["Contiship-ERP"],
	"PROJ-0003": ["afa_erp"],
	"PROJ-0004": ["ob_projects", "ob_revops", "flowlane"],
	"PROJ-0005": ["ssie_core", "webshipper_integration", "ecommerce_integrations"],
	"PROJ-0007": ["bezalel"],
	"PROJ-0009": ["oblanding"],
	"PROJ-0015": ["mlt"],
	"PROJ-0018": ["sumisons_erp"],
	"PROJ-0020": ["pacfully"],
	"PROJ-0021": ["faraday", "faraday-hana-migration"],
	"PROJ-0022": ["sm_drilling"],
	"PROJ-0024": ["campus"],
	"PROJ-0025": ["ssktwins", "ssk-mobile-b2b", "ssk_etl"],
	"PROJ-0026": ["hilux"],
	"PROJ-0029": ["roots_erp", "ob-poultry"],
}


def execute():
	# Patches run before after_migrate adds the fields, and this one needs Project.ob_repositories.
	create_custom_fields(get_custom_fields(), update=True)
	for project, names in KNOWN.items():
		if not frappe.db.exists("Project", project):
			continue
		if frappe.db.exists("OB Project Repository", {"parent": project, "parenttype": "Project"}):
			continue
		doc = frappe.get_doc("Project", project)
		doc.set("ob_repositories", [{"repository": f"{ORG}/{name}"} for name in names])
		doc.flags.ignore_validate = True
		doc.flags.ignore_permissions = True
		doc.save()
