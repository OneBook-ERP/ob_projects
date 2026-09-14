export const CYCLE_STATUS_GROUPS = [
	{ title: 'To Do', statuses: ['Created', 'Assigned'] },
	{ title: 'In Progress', statuses: ['In Progress', 'Owner Rejected', 'Client Rejected'] },
	{ title: 'In Review', statuses: ['Submitted for Review', 'Owner Review'] },
	{ title: 'Client', statuses: ['UAT Queued', 'Client Review'] },
	{ title: 'Done', statuses: ['Client Approved', 'Closed'] },
]

export function groupTasksByStatus(tasks) {
	return CYCLE_STATUS_GROUPS.map((group) => ({
		title: group.title,
		tasks: tasks.filter((task) => group.statuses.includes(task.cycle_status)),
	}))
}

const LEGAL_DRAG_MOVES = [
	{ from: 'To Do', to: 'In Progress', requiredStatus: 'Assigned', toStatus: 'In Progress' },
	{ from: 'In Progress', to: 'In Review', requiredStatus: 'In Progress', toStatus: 'Submitted for Review' },
	{ from: 'In Review', to: 'Client', requiredStatus: 'Submitted for Review', toStatus: 'UAT Queued' },
	{ from: 'In Review', to: 'Client', requiredStatus: 'Owner Review', toStatus: 'UAT Queued' },
]

export function resolveDragMove(fromColumnTitle, toColumnTitle, currentCycleStatus) {
	if (fromColumnTitle === toColumnTitle) return null
	const move = LEGAL_DRAG_MOVES.find(
		(m) => m.from === fromColumnTitle && m.to === toColumnTitle && m.requiredStatus === currentCycleStatus
	)
	return move ? move.toStatus : undefined
}
