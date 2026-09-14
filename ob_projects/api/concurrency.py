import functools
import random
import time

import frappe
from frappe import _

ATTEMPTS = 3


def retry_on_conflict(fn):
	"""Retry a write when another request changed the same row first.

	MariaDB 11.8 runs with innodb_snapshot_isolation, so two overlapping saves to
	one task (two checklist ticks, two quick field edits) make the second fail
	with error 1020 instead of waiting. Rolling back starts a fresh snapshot, and
	the rollback also discards queued after-commit work, so a retry never sends
	duplicate notifications. Don't nest decorated functions: an inner retry would
	roll back the outer call's work.
	"""

	@functools.wraps(fn)
	def wrapper(*args, **kwargs):
		for attempt in range(1, ATTEMPTS + 1):
			try:
				return fn(*args, **kwargs)
			except frappe.QueryDeadlockError:
				frappe.db.rollback()
				if attempt == ATTEMPTS:
					frappe.throw(_("Someone changed this at the same moment. Try again."))
				time.sleep(0.05 * attempt + random.random() * 0.05)

	return wrapper
