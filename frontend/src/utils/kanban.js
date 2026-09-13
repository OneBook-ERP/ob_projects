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
