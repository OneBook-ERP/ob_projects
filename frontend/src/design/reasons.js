// Why a task is on the standup radar, in the order a standup should talk about them.
export const REASONS = {
	bounced: { label: 'Sent back', tone: 'red', title: 'Sent back after review', hint: 'Rework these first — someone is waiting on them.' },
	needs_clarification: { label: 'Needs clarification', tone: 'amber', title: 'Needs clarification', hint: 'Sent back twice or more. Talk to the reviewer before another attempt.' },
	overdue: { label: 'Overdue', tone: 'red', title: 'Past due date', hint: 'The due date has passed.' },
	slipped: { label: 'Slipped', tone: 'amber', title: 'Slipped from plan', hint: 'Worked on an earlier day, with nothing booked since.' },
	review_waiting: { label: 'Review waiting', tone: 'amber', title: 'Waiting on review for days', hint: 'Submitted days ago and still not reviewed — the owner is the bottleneck.' },
	waiting: { label: 'Waiting', tone: 'blue', title: 'Waiting on review or client', hint: 'Out of your hands — chase if it has been a while.' },
	unplanned: { label: 'Not planned', tone: 'gray', title: 'Not planned yet', hint: 'Assigned, but never given time on anyone\'s day.' },
	planned: { label: 'Today', tone: 'gray', title: 'Planned for today', hint: 'On the plan for today.' },
}

// Nothing wrong with these: on the plan, or simply not planned yet. Everything
// else on the radar needs a word in the standup.
export const CALM_REASONS = ['planned', 'unplanned']

export const REASON_ORDER = Object.keys(REASONS)
