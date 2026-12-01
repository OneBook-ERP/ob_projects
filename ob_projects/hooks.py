app_name = "ob_projects"
app_title = "OB Projects"
app_publisher = "Harris2609"
app_description = "Custom projects app built with Frappe UI (Vue.js)"
app_email = "harris@xoro.in"
app_license = "mit"

# Apps
# ------------------

required_apps = ["erpnext"]

# Shown on Frappe's /apps screen and in the Desk app switcher.
add_to_apps_screen = [
	{
		"name": "ob_projects",
		# Bump the version whenever the logo changes: browsers and the server's asset
		# cache keep the old file at an unchanged URL for a long time.
		"logo": "/assets/ob_projects/images/logo.svg?v=2",
		"title": "OB Projects",
		"route": "/ob-projects",
		"has_permission": "ob_projects.api.access.has_app_permission",
	}
]

# Includes in <head>
# ------------------

# include js, css files in header of desk.html
# app_include_css = "/assets/ob_projects/css/ob_projects.css"
# app_include_js = "/assets/ob_projects/js/ob_projects.js"

# include js, css files in header of web template
# web_include_css = "/assets/ob_projects/css/ob_projects.css"
# web_include_js = "/assets/ob_projects/js/ob_projects.js"

# include custom scss in every website theme (without file extension ".scss")
# website_theme_scss = "ob_projects/public/scss/website"

# include js, css files in header of web form
# webform_include_js = {"doctype": "public/js/doctype.js"}
# webform_include_css = {"doctype": "public/css/doctype.css"}

# include js in page
# page_js = {"page" : "public/js/file.js"}

# include js in doctype views
# doctype_js = {"doctype" : "public/js/doctype.js"}
# doctype_list_js = {"doctype" : "public/js/doctype_list.js"}
# doctype_tree_js = {"doctype" : "public/js/doctype_tree.js"}
# doctype_calendar_js = {"doctype" : "public/js/doctype_calendar.js"}

# Svg Icons
# ------------------
# include app icons in desk
# app_include_icons = "ob_projects/public/icons.svg"

# Home Pages
# ----------

# application home page (will override Website Settings)
# home_page = "login"

# Client users (a Contact linked to a Customer) land in OB Projects after login.
get_website_user_home_page = "ob_projects.api.client_access.client_home_page"

# website user home page (by Role)
# role_home_page = {
# 	"Role": "home_page"
# }

# Generators
# ----------

website_route_rules = [
	{"from_route": "/ob-projects/<path:app_path>", "to_route": "ob-projects"},
	{"from_route": "/ob-projects", "to_route": "ob-projects"},
]

# automatically create page for each record of this doctype
# website_generators = ["Web Page"]

# automatically load and sync documents of this doctype from downstream apps
# importable_doctypes = [doctype_1]

# Jinja
# ----------

# add methods and filters to jinja environment
# jinja = {
# 	"methods": "ob_projects.utils.jinja_methods",
# 	"filters": "ob_projects.utils.jinja_filters"
# }

# Installation
# ------------

# before_install = "ob_projects.install.before_install"
after_install = "ob_projects.install.after_install"
after_migrate = "ob_projects.install.after_install"

# Uninstallation
# ------------

# before_uninstall = "ob_projects.uninstall.before_uninstall"
# after_uninstall = "ob_projects.uninstall.after_uninstall"

# Integration Setup
# ------------------
# To set up dependencies/integrations with other apps
# Name of the app being installed is passed as an argument

# before_app_install = "ob_projects.utils.before_app_install"
# after_app_install = "ob_projects.utils.after_app_install"

# Integration Cleanup
# -------------------
# To clean up dependencies/integrations with other apps
# Name of the app being uninstalled is passed as an argument

# before_app_uninstall = "ob_projects.utils.before_app_uninstall"
# after_app_uninstall = "ob_projects.utils.after_app_uninstall"

# Build
# ------------------
# To hook into the build process

# after_build = "ob_projects.build.after_build"

# Desk Notifications
# ------------------
# See frappe.core.notifications.get_notification_config

# notification_config = "ob_projects.notifications.get_notification_config"

# Awesome Bar
# -----------
# Extra search results: list of dicts with label, description, route, index.
# route: ["List", "ToDo"], "/desk/docs/some/page", or "https://example.com"
# awesomebar_search = ["ob_projects.search.awesomebar_results"]

# Permissions
# -----------
# Permissions evaluated in scripted ways

# permission_query_conditions = {
# 	"Event": "frappe.desk.doctype.event.event.get_permission_query_conditions",
# }
#
# has_permission = {
# 	"Event": "frappe.desk.doctype.event.event.has_permission",
# }

# Document Events
# ---------------
# Hook on document methods and events

doc_events = {
	"Task": {
		"validate": ["ob_projects.task_hooks.sync_expected_time", "ob_projects.api.github_issues.validate_task"],
		"on_update": ["ob_projects.realtime.on_task_change", "ob_projects.api.github_issues.on_task_change"],
		"after_insert": "ob_projects.realtime.on_task_change",
		"on_trash": ["ob_projects.realtime.on_task_change", "ob_projects.api.github_issues.on_task_trash"],
	},
	"ToDo": {"on_update": ["ob_projects.realtime.on_todo_change", "ob_projects.api.github_issues.on_assignment_change"]},
	"Comment": {"after_insert": "ob_projects.realtime.on_comment_change"},
	"File": {"after_insert": "ob_projects.realtime.on_file_change"},
	"OB Time Entry": {
		"after_insert": "ob_projects.realtime.on_block_change",
		"on_update": "ob_projects.realtime.on_block_change",
		"on_trash": "ob_projects.realtime.on_block_change",
	},
	"Project": {
		"validate": "ob_projects.api.contribution.validate_project_weights",
		"on_update": [
			"ob_projects.realtime.on_project_change",
			"ob_projects.task_hooks.spread_team_to_tasks",
		]
	},
}

# doc_events = {
# 	"*": {
# 		"on_update": "method",
# 		"on_cancel": "method",
# 		"on_trash": "method"
# 	}
# }

# Scheduled Tasks
# ---------------

scheduler_events = {
	"cron": {
		# Morning digest of due and overdue work, Monday to Saturday.
		"0 8 * * 1-6": ["ob_projects.notifications.send_daily_digest"],
		# Checks every quarter hour whether the set auto-submit time has passed today.
		"*/15 * * * *": ["ob_projects.api.auto_submit.run_auto_submit"],
	},
}

# scheduler_events = {
# 	"all": [
# 		"ob_projects.tasks.all"
# 	],
# 	"daily": [
# 		"ob_projects.tasks.daily"
# 	],
# 	"hourly": [
# 		"ob_projects.tasks.hourly"
# 	],
# 	"weekly": [
# 		"ob_projects.tasks.weekly"
# 	],
# 	"monthly": [
# 		"ob_projects.tasks.monthly"
# 	],
# }

# Testing
# -------

# before_tests = "ob_projects.install.before_tests"

# Extend DocType Class
# ------------------------------
#
# Specify custom mixins to extend the standard doctype controller.
# extend_doctype_class = {
# 	"Task": "ob_projects.custom.task.CustomTaskMixin"
# }

# Overriding Methods
# ------------------------------
#
# override_whitelisted_methods = {
# 	"frappe.desk.doctype.event.event.get_events": "ob_projects.event.get_events"
# }
#
# each overriding function accepts a `data` argument;
# generated from the base implementation of the doctype dashboard,
# along with any modifications made in other Frappe apps
# override_doctype_dashboards = {
# 	"Task": "ob_projects.task.get_dashboard_data"
# }

# exempt linked doctypes from being automatically cancelled
#
# auto_cancel_exempted_doctypes = ["Auto Repeat"]

# Ignore links to specified DocTypes when deleting documents
# -----------------------------------------------------------

# ignore_links_on_delete = ["Communication", "ToDo"]

# Request Events
# ----------------
# before_request = ["ob_projects.utils.before_request"]
# after_request = ["ob_projects.utils.after_request"]

# Job Events
# ----------
# before_job = ["ob_projects.utils.before_job"]
# after_job = ["ob_projects.utils.after_job"]

# User Data Protection
# --------------------

# user_data_fields = [
# 	{
# 		"doctype": "{doctype_1}",
# 		"filter_by": "{filter_by}",
# 		"redact_fields": ["{field_1}", "{field_2}"],
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_2}",
# 		"filter_by": "{filter_by}",
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_3}",
# 		"strict": False,
# 	},
# 	{
# 		"doctype": "{doctype_4}"
# 	}
# ]

# Authentication and authorization
# --------------------------------

# auth_hooks = [
# 	"ob_projects.auth.validate"
# ]

# Automatically update python controller files with type annotations for this app.
# export_python_type_annotations = True

# default_log_clearing_doctypes = {
# 	"Logging DocType Name": 30  # days to retain logs
# }

# Translation
# ------------
# List of apps whose translatable strings should be excluded from this app's translations.
# ignore_translatable_strings_from = []

