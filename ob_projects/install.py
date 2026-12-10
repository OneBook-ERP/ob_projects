import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

from ob_projects.custom_fields import get_custom_fields
from ob_projects.notifications import ensure_notification_type
from ob_projects.setup_defaults import (
	convert_task_type_to_link,
	ensure_desk_logo,
	ensure_modules,
	ensure_settings,
	ensure_task_sizes,
	ensure_timesheet_defaults,
	ensure_task_types,
	ensure_streak_milestones,
	ensure_work_natures,
	ensure_workspace,
)


def after_install():
	# Task types must exist before task_type becomes a link to them.
	ensure_task_types()
	convert_task_type_to_link()
	create_custom_fields(get_custom_fields(), update=True)
	ensure_task_sizes()
	ensure_modules()
	ensure_work_natures()
	ensure_settings()
	ensure_timesheet_defaults()
	ensure_notification_type()
	ensure_streak_milestones()
	ensure_workspace()
	ensure_desk_logo()
