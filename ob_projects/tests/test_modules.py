import uuid

import frappe
from frappe.tests import IntegrationTestCase

from ob_projects.api.modules import NO_MODULE, get_module_progress, get_module_tasks
from ob_projects.api.settings import save_modules


class TestModules(IntegrationTestCase):
	def setUp(self):
		self.suffix = str(uuid.uuid4())[:8]
		self.module = frappe.get_doc(
			doctype="OB Project Module", module_name=f"Module {self.suffix}", sort_order=99
		).insert(ignore_permissions=True)
		self.project = frappe.get_doc(doctype="Project", project_name=f"Module Project {self.suffix}").insert()

	def _task(self, subject, **values):
		return frappe.get_doc(doctype="Task", subject=subject, project=self.project.name, **values).insert()

	def _row(self, rows, key):
		return next(row for row in rows if row["key"] == key)

	def test_progress_counts_tasks_by_state(self):
		self._task("Module done", ob_module=self.module.name, cycle_status="Closed")
		self._task("Module open", ob_module=self.module.name, cycle_status="In Progress")
		self._task("Module review", ob_module=self.module.name, cycle_status="Owner Review")

		row = self._row(get_module_progress(project=self.project.name), self.module.name)

		self.assertEqual(row["total"], 3)
		self.assertEqual(row["done"], 1)
		self.assertEqual(row["in_progress"], 1)
		self.assertEqual(row["in_review"], 1)
		self.assertEqual(row["open"], 2)
		self.assertEqual(row["done_pct"], 33)

	def test_tasks_without_a_module_land_in_their_own_row(self):
		self._task("No module task")

		row = self._row(get_module_progress(project=self.project.name), NO_MODULE)

		self.assertEqual(row["total"], 1)
		self.assertEqual([task.subject for task in get_module_tasks(NO_MODULE, project=self.project.name)], ["No module task"])

	def test_blocked_and_overdue_only_count_open_work(self):
		self._task("Bounced", ob_module=self.module.name, cycle_status="In Progress", bounce_count=1)
		self._task("Bounced and done", ob_module=self.module.name, cycle_status="Closed", bounce_count=2)

		row = self._row(get_module_progress(project=self.project.name), self.module.name)

		self.assertEqual(row["blocked"], 1)

	def test_module_tasks_are_scoped_to_the_module(self):
		mine = self._task("In module", ob_module=self.module.name)
		self._task("Not in module")

		names = [task.name for task in get_module_tasks(self.module.name, project=self.project.name)]

		self.assertEqual(names, [mine.name])

	def test_renaming_a_module_carries_its_tasks(self):
		task = self._task("Renamed module task", ob_module=self.module.name)
		rows = [
			{"name": row.name, "module_name": row.module_name, "description": row.description}
			for row in frappe.get_all("OB Project Module", fields=["name", "module_name", "description"])
		]
		for row in rows:
			if row["name"] == self.module.name:
				row["module_name"] = f"Renamed {self.suffix}"

		save_modules(frappe.as_json(rows))

		task.reload()
		self.assertEqual(task.ob_module, f"Renamed {self.suffix}")

	def test_a_module_in_use_cannot_be_removed(self):
		self._task("Keeps the module", ob_module=self.module.name)
		rows = [
			{"name": row.name, "module_name": row.module_name}
			for row in frappe.get_all("OB Project Module", fields=["name", "module_name"])
			if row.name != self.module.name
		]

		self.assertRaises(frappe.ValidationError, save_modules, frappe.as_json(rows))
