import { STATUS_GROUPS } from './status'
import { dueBucket, todayISO } from './dates'

export const GROUP_BY_OPTIONS = [
	{ label: 'Status', value: 'status' },
	{ label: 'Assignee', value: 'assignee' },
	{ label: 'Project', value: 'project' },
	{ label: 'Due date', value: 'due' },
	{ label: 'Task type', value: 'task_type' },
]

const DUE_BUCKETS = [
	{ key: 'Overdue', accent: 'bg-red-500' },
	{ key: 'Today', accent: 'bg-amber-500', defaults: () => ({ exp_end_date: todayISO() }) },
	{ key: 'This week', accent: 'bg-blue-500' },
	{ key: 'Later', accent: 'bg-gray-400' },
	{ key: 'No due date', accent: 'bg-gray-300' },
]

/**
 * Board columns for a grouping. Every column carries `defaults` — the field
 * values a task added from that column should start with.
 */
export function buildColumns(tasks, groupBy) {
	if (groupBy === 'assignee') return byAssignee(tasks)
	if (groupBy === 'project') return byField(tasks, 'project', (task) => task.project_name || task.project, 'No project')
	if (groupBy === 'task_type') return byField(tasks, 'task_type', (task) => task.task_type, 'No type')
	if (groupBy === 'due') {
		return DUE_BUCKETS.map((bucket) => ({
			key: bucket.key,
			label: bucket.key,
			accent: bucket.accent,
			defaults: bucket.defaults?.() || {},
			tasks: tasks.filter((task) => dueBucket(task.exp_end_date) === bucket.key),
		}))
	}
	return STATUS_GROUPS.map((group) => ({
		...group,
		defaults: {},
		tasks: tasks.filter((task) => group.statuses.includes(task.cycle_status)),
	}))
}

function byAssignee(tasks) {
	const columns = new Map([['', { key: '', label: 'Unassigned', accent: 'bg-amber-500', defaults: {}, tasks: [] }]])
	for (const task of tasks) {
		const person = task.assignees?.[0]
		const key = person?.user || ''
		if (!columns.has(key)) {
			columns.set(key, { key, label: person.full_name, person, accent: 'bg-blue-500', defaults: { assignee: key }, tasks: [] })
		}
		columns.get(key).tasks.push(task)
	}
	const [unassigned, ...people] = columns.values()
	people.sort((a, b) => a.label.localeCompare(b.label))
	return unassigned.tasks.length ? [unassigned, ...people] : people
}

function byField(tasks, field, labelOf, emptyLabel) {
	const columns = new Map()
	for (const task of tasks) {
		const key = task[field] || ''
		if (!columns.has(key)) {
			columns.set(key, {
				key,
				label: labelOf(task) || emptyLabel,
				accent: key ? 'bg-blue-500' : 'bg-gray-300',
				defaults: key ? { [field]: key } : {},
				tasks: [],
			})
		}
		columns.get(key).tasks.push(task)
	}
	return [...columns.values()].sort((a, b) => (!a.key ? 1 : !b.key ? -1 : a.label.localeCompare(b.label)))
}
