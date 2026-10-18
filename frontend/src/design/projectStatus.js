// How a project and a client are going, as worked out by api/projects.py.
// The keys come from the server; only the look lives here.

export const PROJECT_HEALTH = {
	overdue: { label: 'Overdue', tone: 'red', icon: 'lucide-calendar-x' },
	over_budget: { label: 'Over budget', tone: 'red', icon: 'lucide-flame' },
	sent_back: { label: 'Sent back', tone: 'amber', icon: 'lucide-rotate-ccw' },
	with_client: { label: 'With client', tone: 'violet', icon: 'lucide-hourglass' },
	not_started: { label: 'Not started', tone: 'gray', icon: 'lucide-circle-dashed' },
	on_track: { label: 'On track', tone: 'green', icon: 'lucide-circle-check' },
	closed: { label: 'Closed', tone: 'gray', icon: 'lucide-archive' },
}

export const CLIENT_STATUS = {
	in_delivery: { label: 'In delivery', tone: 'blue', icon: 'lucide-rocket' },
	in_uat: { label: 'In UAT', tone: 'violet', icon: 'lucide-flask-conical' },
	onboarding: { label: 'Onboarding', tone: 'amber', icon: 'lucide-handshake' },
	new: { label: 'No projects', tone: 'gray', icon: 'lucide-circle-dashed' },
	completed: { label: 'Completed', tone: 'green', icon: 'lucide-circle-check' },
	disabled: { label: 'Disabled', tone: 'gray', icon: 'lucide-ban' },
}

export const STAGE_TONES = {
	Onboarding: 'amber',
	Kickoff: 'amber',
	'In Delivery': 'blue',
	UAT: 'violet',
	'Go-Live': 'violet',
	Closed: 'gray',
}

/** Status tabs with counts, `All` first, statuses nobody is in left out. */
export function statusTabs(rows, key, statuses) {
	const counts = {}
	for (const row of rows) counts[row[key]] = (counts[row[key]] || 0) + 1
	return [
		{ label: `All ${rows.length}`, value: 'all' },
		...Object.entries(statuses)
			.filter(([status]) => counts[status])
			.map(([status, meta]) => ({ label: `${meta.label} ${counts[status]}`, value: status })),
	]
}
