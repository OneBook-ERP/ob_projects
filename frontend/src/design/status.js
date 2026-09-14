// The single source of truth for how each cycle_status looks and where it sits
// on a board. Nothing else in the app hardcodes a status colour or grouping.

export const STATUS_GROUPS = [
	{ key: 'To Do', label: 'To Do', accent: 'bg-gray-400', statuses: ['Created', 'Assigned'] },
	{ key: 'In Progress', label: 'In Progress', accent: 'bg-blue-500', statuses: ['In Progress', 'Owner Rejected', 'Client Rejected'] },
	{ key: 'In Review', label: 'In Review', accent: 'bg-amber-500', statuses: ['Submitted for Review', 'Owner Review'] },
	{ key: 'Client', label: 'With Client', accent: 'bg-violet-500', statuses: ['UAT Queued', 'Client Review'] },
	{ key: 'Done', label: 'Done', accent: 'bg-green-500', statuses: ['Client Approved', 'Closed'] },
]

const STATUS_META = {
	Created: { dot: 'bg-gray-400', badge: 'gray', clientLabel: 'Planned' },
	Assigned: { dot: 'bg-gray-500', badge: 'gray', clientLabel: 'Planned' },
	'In Progress': { dot: 'bg-blue-500', badge: 'blue', clientLabel: 'In progress' },
	'Owner Rejected': { dot: 'bg-red-500', badge: 'red', clientLabel: 'In progress' },
	'Client Rejected': { dot: 'bg-red-500', badge: 'red', clientLabel: 'Reworking your feedback' },
	'Submitted for Review': { dot: 'bg-amber-500', badge: 'orange', clientLabel: 'In internal review' },
	'Owner Review': { dot: 'bg-amber-500', badge: 'orange', clientLabel: 'In internal review' },
	'UAT Queued': { dot: 'bg-violet-500', badge: 'blue', clientLabel: 'Ready for your review' },
	'Client Review': { dot: 'bg-violet-500', badge: 'blue', clientLabel: 'Ready for your review' },
	'Client Approved': { dot: 'bg-green-500', badge: 'green', clientLabel: 'Approved' },
	Closed: { dot: 'bg-green-600', badge: 'green', clientLabel: 'Done' },
}

const FALLBACK = { dot: 'bg-gray-300', badge: 'gray' }

export function statusMeta(status) {
	return STATUS_META[status] || FALLBACK
}

export function statusLabel(status, { forClient = false } = {}) {
	return (forClient && STATUS_META[status]?.clientLabel) || status || 'Unknown'
}

export function groupOf(status) {
	return STATUS_GROUPS.find((group) => group.statuses.includes(status))?.key
}

export function isDone(status) {
	return groupOf(status) === 'Done'
}
