from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, get_first_day, get_last_day, getdate, today

from ob_projects.api import contribution
from ob_projects.api.blocks import create_block
from ob_projects.api.contribution import get_contribution_report, save_contribution_weights
from ob_projects.api.tasks import quick_add_task
from ob_projects.api.timesheets import submit_day
from ob_projects.setup_defaults import ensure_timesheet_defaults
from ob_projects.tests.test_costing import _company


class TestContribution(IntegrationTestCase):
	"""A project's value credited across the people who won, built and rolled it out."""

	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		ensure_timesheet_defaults()

	def setUp(self):
		frappe.set_user("Administrator")
		self.suffix = frappe.generate_hash(length=6)
		self._weights(30, 50, 20)
		for name, role in ((f"Build {self.suffix}", "Development"), (f"Rollout {self.suffix}", "Implementation")):
			frappe.get_doc(doctype="Task Type", __newname=name, ob_role=role).insert()
		self.project = frappe.get_doc(
			doctype="Project", project_name=f"Credit Project {self.suffix}", contract_value=100000, company=_company()
		).insert().name
		self.start, self.end = get_first_day(add_days(today(), -1)), get_last_day(add_days(today(), -1))

	def tearDown(self):
		frappe.set_user("Administrator")

	def _weights(self, sales, development, implementation):
		for field, value in (("sales_weight", sales), ("development_weight", development), ("implementation_weight", implementation)):
			frappe.db.set_single_value("OB Projects Settings", field, value)
		frappe.clear_document_cache("OB Projects Settings", "OB Projects Settings")

	def _person(self, prefix):
		email = f"credit-{prefix}-{self.suffix}@example.com"
		user = frappe.get_doc(doctype="User", email=email, first_name=prefix.title(), send_welcome_email=0).insert(
			ignore_permissions=True
		)
		user.add_roles("Projects User")
		if not frappe.db.exists("Gender", "Other"):
			frappe.get_doc(doctype="Gender", gender="Other").insert(ignore_permissions=True)
		frappe.get_doc(
			doctype="Employee",
			first_name=prefix.title(),
			gender="Other",
			date_of_birth="1990-01-01",
			date_of_joining="2024-01-01",
			company=_company(),
			status="Active",
			user_id=email,
			create_user_permission=0,
		).insert(ignore_permissions=True)
		return email

	def _work(self, user, kind, hours, day=None):
		day = day or add_days(today(), -1)
		card = quick_add_task(f"{kind} work", self.project, assignee=user)
		frappe.db.set_value("Task", card["name"], "task_type", f"{kind} {self.suffix}" if kind in ("Build", "Rollout") else None)
		frappe.set_user(user)
		create_block(f"{day} 09:00:00", f"{day} {9 + hours:02d}:00:00", task=card["name"])
		submit_day(day)
		frappe.set_user("Administrator")

	def _report(self, received=None):
		with patch.object(contribution, "_received", return_value=received or {}):
			report = get_contribution_report(self.start, self.end)
		return {row["user"]: row for row in report["people"]}, report

	def test_development_is_shared_by_the_hours_each_person_put_in(self):
		asha, ravi = self._person("asha"), self._person("ravi")
		self._work(asha, "Build", 3)
		self._work(ravi, "Build", 1)

		people, _report = self._report()

		# Development is half of 100,000, split 3:1.
		self.assertEqual(people[asha]["contribution"], 37500)
		self.assertEqual(people[ravi]["contribution"], 12500)
		self.assertEqual(people[asha]["lines"][0]["share_pct"], 75.0)

	def test_rollout_work_earns_the_implementation_share(self):
		asha = self._person("asha")
		self._work(asha, "Rollout", 2)

		line = self._report()[0][asha]["lines"][0]

		self.assertEqual((line["role"], line["contribution"]), ("Implementation", 20000))

	def test_untyped_work_counts_as_development(self):
		asha = self._person("asha")
		self._work(asha, "Untyped", 2)

		self.assertEqual(self._report()[0][asha]["lines"][0]["role"], "Development")

	def test_what_was_received_follows_the_same_shares(self):
		asha = self._person("asha")
		self._work(asha, "Build", 2)

		people, _report = self._report(received={self.project: 40000})

		self.assertEqual((people[asha]["contribution"], people[asha]["received"]), (50000, 20000))

	def test_a_project_can_set_its_own_split(self):
		asha = self._person("asha")
		frappe.db.set_value("Project", self.project, {"ob_sales_weight": 10, "ob_development_weight": 80, "ob_implementation_weight": 10})
		self._work(asha, "Build", 2)

		self.assertEqual(self._report()[0][asha]["contribution"], 80000)

	def test_a_split_must_add_up_to_a_hundred(self):
		project = frappe.get_doc("Project", self.project)
		project.ob_sales_weight, project.ob_development_weight, project.ob_implementation_weight = 30, 30, 30
		self.assertRaises(frappe.ValidationError, project.save)
		self.assertRaises(frappe.ValidationError, save_contribution_weights, 30, 30, 30)

	def test_the_deal_owner_earns_the_sales_share_in_the_month_it_was_won(self):
		seller = self._person("seller")
		deal = frappe._dict(
			name="DEAL-1", deal_owner=seller, implementation_fee=200000, closed_date=add_days(today(), -1), modified=None
		)
		frappe.db.set_value("Project", self.project, "ob_deal", None)
		with patch.object(contribution, "_deals", return_value={None: {**deal, "won_on": getdate(deal.closed_date)}}):
			people, _report = self._report()

		line = people[seller]["lines"][0]
		# The deal's implementation fee is the value, not the project's contract value.
		self.assertEqual((line["role"], line["contribution"]), ("Sales", 60000))

	def test_a_project_with_hours_but_no_value_is_listed_as_missing(self):
		asha = self._person("asha")
		frappe.db.set_value("Project", self.project, "contract_value", 0)
		self._work(asha, "Build", 1)

		_people, report = self._report()

		self.assertIn(self.project, [row["project"] for row in report["missing"] if row["reason"] == "no_value"])

	def test_only_system_managers_see_it(self):
		frappe.set_user(self._person("asha"))
		self.assertRaises(frappe.PermissionError, get_contribution_report, self.start, self.end)

	def test_received_money_is_read_from_the_projects_invoices(self):
		# No invoices yet: nothing received, and the query itself runs.
		self.assertEqual(contribution._received([self.project]), {})
