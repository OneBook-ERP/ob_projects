import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, getdate, today

from ob_projects.api.attendance import get_attendance, get_attendance_range
from ob_projects.api.teams import save_team
from ob_projects.tests.test_teams import _company


class TestAttendance(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		self.suffix = frappe.generate_hash(length=6)
		self.yesterday = add_days(today(), -1)
		self.people = {name: self._employee(name) for name in ("asha", "bala", "chitra", "dev")}
		save_team(
			team_name=f"Attendance Team {self.suffix}",
			members=frappe.as_json([user for user, _employee in self.people.values()]),
		)
		self.team = f"Attendance Team {self.suffix}"

	def tearDown(self):
		frappe.set_user("Administrator")

	def _employee(self, prefix, role="Projects User"):
		email = f"att-{prefix}-{self.suffix}@example.com"
		user = frappe.get_doc(
			doctype="User", email=email, first_name=prefix.title(), send_welcome_email=0
		).insert(ignore_permissions=True)
		user.add_roles(role)
		if not frappe.db.exists("Gender", "Other"):
			frappe.get_doc(doctype="Gender", gender="Other").insert(ignore_permissions=True)
		employee = frappe.get_doc(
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
		return email, employee.name

	def _punch(self, who, day, clock, log_type):
		frappe.get_doc(
			doctype="Employee Checkin",
			employee=self.people[who][1],
			time=f"{day} {clock}",
			log_type=log_type,
		).insert(ignore_permissions=True)

	def _leave(self, who, day, half_day=0):
		# Inserted directly: a real application needs an allocation, a leave
		# approver and a policy, none of which this view reads.
		leave = frappe.get_doc(
			doctype="Leave Application",
			employee=self.people[who][1],
			leave_type=self._leave_type(),
			from_date=day,
			to_date=day,
			half_day=half_day,
			half_day_date=day if half_day else None,
			status="Approved",
			docstatus=1,
			company=_company(),
			posting_date=day,
		)
		leave.name = frappe.generate_hash(length=10)
		leave.db_insert()

	def _leave_type(self):
		if not frappe.db.exists("Leave Type", "Attendance Test Leave"):
			frappe.get_doc(doctype="Leave Type", leave_type_name="Attendance Test Leave").insert(ignore_permissions=True)
		return "Attendance Test Leave"

	def _board(self, day):
		board = get_attendance(date=day, team=self.team)
		return board, {row["user"]: row for row in board["rows"]}

	def test_a_day_with_a_check_in_and_out_is_present(self):
		self._punch("asha", self.yesterday, "09:58:00", "IN")
		self._punch("asha", self.yesterday, "18:40:00", "OUT")

		_board, rows = self._board(self.yesterday)
		asha = rows[self.people["asha"][0]]

		self.assertEqual(asha["status"], "present")
		self.assertEqual(str(asha["first_in"]), f"{self.yesterday} 09:58:00")
		self.assertEqual(str(asha["last_out"]), f"{self.yesterday} 18:40:00")
		self.assertAlmostEqual(asha["hours"], 8.7, places=1)

	def test_an_earlier_day_left_on_in_is_not_checked_out(self):
		self._punch("bala", self.yesterday, "10:05:00", "IN")

		_board, rows = self._board(self.yesterday)

		self.assertEqual(rows[self.people["bala"][0]]["status"], "not_checked_out")

	def test_today_on_in_is_still_in(self):
		self._punch("bala", today(), "00:01:00", "IN")

		_board, rows = self._board(today())

		self.assertEqual(rows[self.people["bala"][0]]["status"], "in")

	def test_an_approved_leave_is_on_leave(self):
		self._leave("chitra", self.yesterday)

		_board, rows = self._board(self.yesterday)

		self.assertEqual(rows[self.people["chitra"][0]]["status"], "on_leave")
		self.assertEqual(rows[self.people["chitra"][0]]["leave_type"], "Attendance Test Leave")

	def test_a_half_day_leave_with_a_check_in_is_present(self):
		self._leave("chitra", self.yesterday, half_day=1)
		self._punch("chitra", self.yesterday, "14:00:00", "IN")
		self._punch("chitra", self.yesterday, "18:30:00", "OUT")

		_board, rows = self._board(self.yesterday)
		chitra = rows[self.people["chitra"][0]]

		self.assertEqual(chitra["status"], "present")
		self.assertTrue(chitra["half_day"])

	def test_nothing_on_an_earlier_day_is_absent_and_nothing_yet_today_is_not_in(self):
		self.assertEqual(self._board(self.yesterday)[1][self.people["dev"][0]]["status"], "absent")
		self.assertEqual(self._board(today())[1][self.people["dev"][0]]["status"], "not_in")

	def test_a_holiday_is_nobodys_absence(self):
		holidays = frappe.get_doc(
			doctype="Holiday List",
			holiday_list_name=f"Attendance Holidays {self.suffix}",
			from_date=add_days(self.yesterday, -30),
			to_date=add_days(self.yesterday, 30),
			holidays=[{"holiday_date": self.yesterday, "description": "Festival"}],
		).insert(ignore_permissions=True)
		# Frappe HR reads holidays from an assignment, not the Employee field.
		frappe.get_doc(
			doctype="Holiday List Assignment",
			applicable_for="Employee",
			assigned_to=self.people["dev"][1],
			holiday_list=holidays.name,
			from_date=add_days(self.yesterday, -30),
		).submit()

		_board, rows = self._board(self.yesterday)

		self.assertEqual(rows[self.people["dev"][0]]["status"], "holiday")

	def test_the_counts_add_up(self):
		self._punch("asha", self.yesterday, "10:00:00", "IN")
		self._punch("asha", self.yesterday, "18:00:00", "OUT")
		self._punch("bala", self.yesterday, "10:00:00", "IN")
		self._leave("chitra", self.yesterday)

		board, _rows = self._board(self.yesterday)

		self.assertEqual(
			board["counts"], {"present": 2, "not_checked_out": 1, "on_leave": 1, "absent": 1, "holiday": 0}
		)
		self.assertEqual(getdate(board["date"]), getdate(self.yesterday))

	def test_only_managers_and_hr_see_attendance(self):
		frappe.set_user(self.people["asha"][0])
		self.assertRaises(frappe.PermissionError, get_attendance, date=self.yesterday)

		hr_user, _employee = self._employee("hr", role="HR User")
		frappe.set_user(hr_user)
		self.assertTrue(get_attendance(date=self.yesterday)["rows"])

	def _grid(self, start, end):
		grid = get_attendance_range(start=start, end=end, team=self.team)
		return grid, {row["user"]: row for row in grid["people"]}

	def test_a_range_shows_each_persons_days_and_totals(self):
		first, second = add_days(today(), -3), add_days(today(), -2)
		self._punch("asha", first, "10:00:00", "IN")
		self._punch("asha", first, "18:00:00", "OUT")
		self._punch("asha", second, "10:00:00", "IN")
		self._leave("chitra", first)
		self._leave("chitra", second, half_day=1)
		self._punch("chitra", second, "14:00:00", "IN")
		self._punch("chitra", second, "18:00:00", "OUT")

		grid, people = self._grid(first, second)
		asha, chitra = people[self.people["asha"][0]], people[self.people["chitra"][0]]

		self.assertEqual(grid["days"], [str(getdate(first)), str(getdate(second))])
		self.assertEqual([asha["days"][day]["status"] for day in grid["days"]], ["present", "not_checked_out"])
		self.assertEqual((asha["totals"]["present"], asha["totals"]["not_checked_out"], asha["totals"]["hours"]), (2, 1, 8))
		self.assertEqual([chitra["days"][day]["status"] for day in grid["days"]], ["on_leave", "present"])
		self.assertEqual((chitra["totals"]["on_leave"], chitra["totals"]["present"]), (1.5, 1))
		self.assertEqual(people[self.people["dev"][0]]["totals"]["absent"], 2)

	def test_days_still_to_come_are_left_blank(self):
		grid, people = self._grid(today(), add_days(today(), 2))
		dev = people[self.people["dev"][0]]

		self.assertEqual([dev["days"][day]["status"] for day in grid["days"]], ["not_in", "upcoming", "upcoming"])

	def test_a_range_is_a_month_at_most(self):
		self.assertRaises(frappe.ValidationError, get_attendance_range, start=add_days(today(), -40), end=today())
