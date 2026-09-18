import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, get_first_day, today

from ob_projects.api.blocks import create_block
from ob_projects.api.costing import billing_rate, cost_rate, working_days
from ob_projects.api.projects import create_project
from ob_projects.api.reports import get_delivery_report, get_people_report, get_task_report
from ob_projects.api.sales import create_sales_order, save_agreement
from ob_projects.api.tasks import quick_add_task
from ob_projects.api.timesheets import submit_day


def _company():
	if not frappe.db.exists("Company", "_Test Company"):
		frappe.get_doc(
			doctype="Company", company_name="_Test Company", abbr="TC", default_currency="INR"
		).insert(ignore_permissions=True)
	return "_Test Company"


class TestCosting(IntegrationTestCase):
	"""Hours turned into money: pay from HR, value from the sale."""

	def setUp(self):
		frappe.set_user("Administrator")
		self.suffix = frappe.generate_hash(length=6)
		self.company = _company()
		self.user, self.employee = self._person()
		self.customer = frappe.get_doc(
			doctype="Customer", customer_name=f"Money Client {self.suffix}", customer_type="Company"
		).insert().name
		self.project = create_project(
			f"Money Project {self.suffix}", self.customer, project_owner="Administrator", estimated_hours=10
		)["name"]
		frappe.db.set_value("Project", self.project, "company", self.company)

	def tearDown(self):
		frappe.set_user("Administrator")

	def _person(self):
		email = f"cost-{self.suffix}@example.com"
		user = frappe.get_doc(
			doctype="User", email=email, first_name="Cost Tester", send_welcome_email=0
		).insert(ignore_permissions=True)
		user.add_roles("Projects User")
		if not frappe.db.exists("Gender", "Other"):
			frappe.get_doc(doctype="Gender", gender="Other").insert(ignore_permissions=True)
		employee = frappe.get_doc(
			doctype="Employee",
			first_name="Cost Tester",
			gender="Other",
			date_of_birth="1990-01-01",
			date_of_joining="2024-01-01",
			company=self.company,
			status="Active",
			user_id=email,
			create_user_permission=0,
		).insert(ignore_permissions=True)
		return email, employee.name

	def _paid(self, base, from_date=None):
		"""Put the person on a monthly salary, the way HR would."""
		structure = f"Monthly {self.suffix}"
		if not frappe.db.exists("Salary Structure", structure):
			component = f"Basic {self.suffix}"
			if not frappe.db.exists("Salary Component", component):
				frappe.get_doc(
					doctype="Salary Component",
					salary_component=component,
					type="Earning",
					salary_component_abbr="B",
				).insert(ignore_permissions=True)
			doc = frappe.get_doc(
				doctype="Salary Structure",
				name=structure,
				company=self.company,
				payroll_frequency="Monthly",
				currency="INR",
				earnings=[{"salary_component": component, "amount": base}],
			).insert(ignore_permissions=True)
			doc.submit()
		assignment = frappe.get_doc(
			doctype="Salary Structure Assignment",
			employee=self.employee,
			salary_structure=structure,
			company=self.company,
			currency="INR",
			from_date=from_date or get_first_day(today()),
			base=base,
		).insert(ignore_permissions=True)
		assignment.submit()

	def _log(self, hours, day=None, subject="Paid work"):
		card = quick_add_task(subject, self.project, assignee=self.user, task_size="M")
		day = day or add_days(today(), -1)
		frappe.set_user(self.user)
		create_block(f"{day} 09:00:00", f"{day} {9 + hours:02d}:00:00", task=card["name"])
		submit_day(day)
		frappe.set_user("Administrator")
		return card

	def test_a_salary_becomes_an_hourly_cost(self):
		self._paid(base=96000)

		month_hours = working_days(get_first_day(today()), frappe.utils.get_last_day(today())) * 8
		self.assertEqual(cost_rate(self.user, today()), round(96000 / month_hours, 2))

	def test_overhead_loads_the_rate(self):
		self._paid(base=96000)
		frappe.db.set_single_value("OB Projects Settings", "overhead_multiplier", 1.5)
		frappe.clear_document_cache("OB Projects Settings", "OB Projects Settings")
		try:
			month_hours = working_days(get_first_day(today()), frappe.utils.get_last_day(today())) * 8
			self.assertEqual(cost_rate(self.user, today()), round(96000 / month_hours * 1.5, 2))
		finally:
			frappe.db.set_single_value("OB Projects Settings", "overhead_multiplier", 1)
			frappe.clear_document_cache("OB Projects Settings", "OB Projects Settings")

	def test_someone_with_no_salary_on_record_costs_nothing(self):
		self.assertEqual(cost_rate(self.user, today()), 0)

	def test_the_agreed_price_becomes_an_hourly_value(self):
		save_agreement(self.project, "Fixed Price", agreed_hours=100, contract_value=500000)

		self.assertEqual(billing_rate(self.project), 5000)

	def test_submitting_a_day_freezes_both_rates_on_the_row(self):
		self._paid(base=96000)
		save_agreement(self.project, "Fixed Price", agreed_hours=100, contract_value=500000)

		card = self._log(hours=4)

		[row] = frappe.get_all(
			"Timesheet Detail",
			filters={"task": card["name"]},
			fields=["costing_rate", "billing_rate", "costing_amount", "billing_amount", "hours"],
		)
		self.assertEqual(row.costing_rate, cost_rate(self.user, today()))
		self.assertEqual(row.billing_rate, 5000)
		self.assertEqual(row.costing_amount, round(row.costing_rate * 4, 2))
		self.assertEqual(row.billing_amount, 20000)
		# ERPNext rolls the money up on its own.
		self.assertEqual(frappe.db.get_value("Task", card["name"], "total_costing_amount"), row.costing_amount)

	def test_a_later_raise_leaves_booked_hours_alone(self):
		self._paid(base=96000)
		card = self._log(hours=4)
		booked = frappe.db.get_value("Timesheet Detail", {"task": card["name"]}, "costing_rate")

		self._paid(base=192000, from_date=today())

		self.assertEqual(frappe.db.get_value("Timesheet Detail", {"task": card["name"]}, "costing_rate"), booked)
		self.assertGreater(cost_rate(self.user, today()), booked)

	def test_the_delivery_report_reads_cost_value_and_margin(self):
		self._paid(base=96000)
		save_agreement(self.project, "Fixed Price", agreed_hours=100, contract_value=500000)
		self._log(hours=4)

		row = next(row for row in get_delivery_report() if row["name"] == self.project)

		self.assertEqual(row["contract_value"], 500000)
		self.assertEqual(row["hourly_value"], 5000)
		self.assertGreater(row["cost_amount"], 0)
		# Fixed price earns as it delivers: nothing closed yet, so nothing earned.
		self.assertEqual(row["earned_amount"], 0)

	def test_people_and_task_reports_carry_the_money(self):
		self._paid(base=96000)
		save_agreement(self.project, "Fixed Price", agreed_hours=100, contract_value=500000)
		card = self._log(hours=4)

		person = next(
			row for row in get_people_report(start=add_days(today(), -3), end=today())["people"]
			if row["user"] == self.user
		)
		self.assertGreater(person["cost_amount"], 0)
		self.assertEqual(person["value_amount"], 20000)
		self.assertEqual(person["cost_rate"], cost_rate(self.user, today()))

		task = next(
			row for row in get_task_report(start=add_days(today(), -3), end=today(), project=self.project)
			if row["name"] == card["name"]
		)
		self.assertEqual(task["value_amount"], 20000)
		self.assertEqual(task["margin_amount"], round(20000 - task["cost_amount"], 2))

	def test_the_sale_becomes_a_sales_order(self):
		save_agreement(self.project, "Fixed Price", agreed_hours=100, contract_value=500000)

		sale = create_sales_order(self.project, submit=True)

		self.assertEqual(len(sale["orders"]), 1)
		order = frappe.get_doc("Sales Order", sale["orders"][0]["name"])
		self.assertEqual(order.docstatus, 1)
		self.assertEqual(order.project, self.project)
		self.assertEqual(order.items[0].qty, 100)
		self.assertEqual(order.items[0].rate, 5000)
		self.assertEqual(frappe.db.get_value("Project", self.project, "total_sales_amount"), 500000)

	def test_a_sale_needs_the_agreement_first(self):
		self.assertRaises(frappe.ValidationError, create_sales_order, self.project)
