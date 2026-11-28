"""Submitting yesterday for whoever did not, at a time set in Settings.

Hours left on My Day never reach costing or billing until a timesheet is
submitted, so once a day — at the set time — the previous working day goes in
from each person's blocks. They are told, and a day submitted for them does not
keep their streak.
"""

import frappe
from frappe.utils import add_days, format_date, get_datetime, get_time, getdate, now_datetime

from ob_projects.api.streaks import working_days_back
from ob_projects.api.timesheets import _rows_for, _timesheet_for, submit_day_for
from ob_projects.notifications import APP_PATH, NOTIFICATION_TYPE


def run_auto_submit(now=None):
	"""Called every quarter hour; does its work once, on the first call past the set time."""
	settings = frappe.get_single("OB Projects Settings")
	now = get_datetime(now or now_datetime())
	if not settings.auto_submit_timesheets or now.time() < get_time(settings.auto_submit_time or "12:00:00"):
		return
	if settings.last_auto_submit_on and getdate(settings.last_auto_submit_on) >= now.date():
		return
	# Claimed before the work, so a slow run is not started again by the next tick.
	frappe.db.set_single_value("OB Projects Settings", "last_auto_submit_on", now.date())
	_commit()

	day = previous_working_day(now.date())
	for user in _people():
		_submit_for(user, day)


def previous_working_day(date):
	"""The last working day before `date`: Saturday, on a Monday or a Sunday."""
	return working_days_back(add_days(getdate(date), -1), 1)[0]


def _people():
	return frappe.get_all(
		"Employee", filters={"status": "Active", "user_id": ["is", "set"]}, pluck="user_id"
	)


def _submit_for(user, day):
	if _timesheet_for(user, day) or not _rows_for(user, day):
		return
	# One person's failure is rolled back alone; everyone else's day still goes in.
	frappe.db.savepoint("auto_submit")
	try:
		sheet = submit_day_for(user, day, auto=True)
	except Exception:
		frappe.db.rollback(save_point="auto_submit")
		frappe.log_error(title=f"Automatic timesheet failed: {user} {day}")
		_tell(user, day, f"Your timesheet for <strong>{format_date(day)}</strong> could not be submitted for you. Please submit it from My Day.")
		return
	_commit()
	_tell(
		user,
		day,
		f"Your timesheet for <strong>{format_date(day)}</strong> was submitted for you "
		f"(<strong>{sheet.total_hours:g}h</strong>). Check it in My Day; changes now go through Desk.",
	)


def _tell(user, day, subject):
	from frappe.desk.doctype.notification_log.notification_log import enqueue_create_notification
	from frappe.utils import get_url

	enqueue_create_notification(
		[user],
		{
			"type": NOTIFICATION_TYPE,
			"subject": subject,
			"link": get_url(f"{APP_PATH}/my-day?date={day}"),
		},
	)


def _commit():
	# Each person's day is committed as it goes in, so a later failure cannot undo
	# it. Tests run inside one transaction that is rolled back afterwards.
	if not frappe.flags.in_test:
		frappe.db.commit()
