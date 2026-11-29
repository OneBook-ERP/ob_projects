from ob_projects.api.costing import rerate_submitted_hours


def execute():
	# Cost was read from Basic alone; every submitted hour is priced again on gross pay.
	rerate_submitted_hours()
