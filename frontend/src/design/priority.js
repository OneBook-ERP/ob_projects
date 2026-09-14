// ERPNext's own Task priorities, most urgent first.
export const PRIORITY_META = {
	Urgent: { tone: 'red', rank: 0 },
	High: { tone: 'amber', rank: 1 },
	Medium: { tone: 'gray', rank: 2 },
	Low: { tone: 'gray', rank: 3 },
}

export function priorityMeta(priority) {
	return PRIORITY_META[priority] || { tone: 'gray', rank: 4 }
}

/** Only priorities that change what someone does next earn space on a card. */
export function priorityOnCard(priority) {
	return priority === 'Urgent' || priority === 'High'
}
