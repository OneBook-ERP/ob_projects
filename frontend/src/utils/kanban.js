import { STATUS_GROUPS } from '../design/status'

export const CYCLE_STATUS_GROUPS = STATUS_GROUPS

export function groupTasksByStatus(tasks) {
	return STATUS_GROUPS.map((group) => ({
		...group,
		tasks: tasks.filter((task) => group.statuses.includes(task.cycle_status)),
	}))
}

// The only status changes a drag may make. Every other drop is refused, because
// transition_task's state machine only permits single legal hops — and moves
// that need a written reason (rejections) stay button-driven.
const LEGAL_DRAG_MOVES = [
	{ from: 'To Do', to: 'In Progress', requiredStatus: 'Assigned', toStatus: 'In Progress' },
	{ from: 'In Progress', to: 'In Review', requiredStatus: 'In Progress', toStatus: 'Submitted for Review' },
	{ from: 'In Review', to: 'Client', requiredStatus: 'Submitted for Review', toStatus: 'UAT Queued', ownerOnly: true },
	{ from: 'In Review', to: 'Client', requiredStatus: 'Owner Review', toStatus: 'UAT Queued', ownerOnly: true },
]

export function resolveDragMove(fromColumnKey, toColumnKey, currentCycleStatus) {
	if (fromColumnKey === toColumnKey) return null
	const move = LEGAL_DRAG_MOVES.find(
		(m) => m.from === fromColumnKey && m.to === toColumnKey && m.requiredStatus === currentCycleStatus,
	)
	return move ? move.toStatus : undefined
}

/** Column keys a task being dragged may legally drop into, for highlighting during the drag. */
export function legalDropColumns(fromColumnKey, currentCycleStatus, { canReview = false } = {}) {
	return new Set(
		LEGAL_DRAG_MOVES.filter(
			(m) => m.from === fromColumnKey && m.requiredStatus === currentCycleStatus && (!m.ownerOnly || canReview),
		).map((m) => m.to),
	)
}

/** Why a status can't be dragged anywhere, shown when the user tries. */
export function blockedDragHint(currentCycleStatus) {
	if (currentCycleStatus === 'Created') return 'Assign this task before starting it.'
	if (['Submitted for Review', 'Owner Review'].includes(currentCycleStatus)) return 'Only the project owner can approve this.'
	if (['UAT Queued', 'Client Review'].includes(currentCycleStatus)) return 'Waiting for the client to approve.'
	if (currentCycleStatus === 'Client Approved') return 'Close this task from its detail panel.'
	return null
}
