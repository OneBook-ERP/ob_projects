"""Recording the sale.

A project is agreed as a price for a number of hours. That agreement becomes a
Sales Order in ERPNext — the client, the project, and one line of service hours
— so Accounts bill from the same document the delivery team is measured against.
"""

import frappe
from frappe import _
from frappe.utils import flt, getdate, today

from ob_projects.api.access import assert_internal
from ob_projects.api.costing import billing_rate
from ob_projects.api.settings import can_manage

SERVICE_ITEM = "Implementation Services"


@frappe.whitelist()
def get_sale(project):
	"""The agreement on this project, and any Sales Orders already raised for it."""
	assert_internal()
	agreed = frappe.db.get_value(
		"Project",
		project,
		["project_name", "customer", "company", "billing_type", "agreed_hours", "contract_value"],
		as_dict=True,
	)
	if not agreed:
		frappe.throw(_("That project no longer exists."))
	return {
		**agreed,
		"hourly_value": billing_rate(project),
		"can_manage": can_manage(),
		"orders": frappe.get_all(
			"Sales Order",
			filters={"project": project, "docstatus": ["<", 2]},
			fields=["name", "transaction_date", "grand_total", "status", "docstatus", "currency"],
			order_by="creation desc",
		),
	}


@frappe.whitelist(methods=["POST"])
def save_agreement(project, billing_type, agreed_hours, contract_value):
	"""What the client agreed to: a price, and the hours it was agreed for."""
	_assert_can_sell()
	if flt(agreed_hours) < 0 or flt(contract_value) < 0:
		frappe.throw(_("Hours and value can't be negative."))
	frappe.db.set_value(
		"Project",
		project,
		{
			"billing_type": billing_type or "Fixed Price",
			"agreed_hours": flt(agreed_hours),
			"contract_value": flt(contract_value),
		},
	)
	return get_sale(project)


@frappe.whitelist(methods=["POST"])
def create_sales_order(project, submit=False):
	"""Raise the Sales Order for what was agreed."""
	_assert_can_sell()
	agreed = frappe.db.get_value(
		"Project",
		project,
		["customer", "company", "project_name", "agreed_hours", "contract_value"],
		as_dict=True,
	)
	if not agreed.customer:
		frappe.throw(_("Give the project a client before selling it."))
	if not (flt(agreed.agreed_hours) and flt(agreed.contract_value)):
		frappe.throw(_("Record the agreed hours and the contract value first."))

	order = frappe.get_doc(
		doctype="Sales Order",
		customer=agreed.customer,
		company=agreed.company or frappe.defaults.get_user_default("Company"),
		project=project,
		transaction_date=today(),
		delivery_date=frappe.db.get_value("Project", project, "expected_end_date") or today(),
		items=[
			{
				"item_code": ensure_service_item(),
				"description": _("Implementation hours for {0}").format(agreed.project_name),
				"qty": flt(agreed.agreed_hours),
				"rate": billing_rate(project),
				"delivery_date": frappe.db.get_value("Project", project, "expected_end_date") or today(),
			}
		],
	)
	order.insert()
	if frappe.parse_json(submit):
		order.submit()
	return get_sale(project)


def ensure_service_item():
	"""The item hours are sold as. Named in Settings, created once if missing."""
	from ob_projects.api.costing import settings

	chosen = settings().service_item
	if chosen and frappe.db.exists("Item", chosen):
		return chosen

	if not frappe.db.exists("Item", SERVICE_ITEM):
		group = frappe.db.get_value("Item Group", {"item_group_name": "Services"}) or frappe.db.get_value(
			"Item Group", {"is_group": 0}
		)
		frappe.get_doc(
			doctype="Item",
			item_code=SERVICE_ITEM,
			item_name=SERVICE_ITEM,
			item_group=group,
			stock_uom="Hour" if frappe.db.exists("UOM", "Hour") else "Nos",
			sales_uom="Hour" if frappe.db.exists("UOM", "Hour") else None,
			is_stock_item=0,
			include_item_in_manufacturing=0,
		).insert(ignore_permissions=True)
	if not chosen:
		frappe.db.set_single_value("OB Projects Settings", "service_item", SERVICE_ITEM)
		frappe.clear_document_cache("OB Projects Settings", "OB Projects Settings")
	return SERVICE_ITEM


def _assert_can_sell():
	assert_internal()
	if not can_manage():
		frappe.throw(_("Only Projects Managers can record what was sold."), frappe.PermissionError)
