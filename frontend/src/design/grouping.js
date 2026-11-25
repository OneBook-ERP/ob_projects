import { STATUS_GROUPS } from './status'
import { dueBucket, todayISO } from './dates'
import { PRIORITY_META } from './priority'
import { meta } from '../stores/meta'
import { REASON_ORDER, REASONS } from './reasons'

export const GROUP_BY_OPTIONS = [
	{ label: 'Status', value: 'status' },
	{ label: 'Assignee', value: 'assignee' },
	{ label: 'Project', value: 'project' },
	{ label: 'Due date', value: 'due' },
	{ label: 'Priority', value: 'priority' },
	{ label: 'Size', value: 'size' },
	{ label: 'Task type', value: 'task_type' },
	{ label: 'Module', value: 'ob_module' },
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
	if (groupBy === 'reason') return byReason(tasks)
	if (groupBy === 'priority') return byPriority(tasks)
	if (groupBy === 'size') return bySize(tasks)
	if (groupBy === 'project') return byField(tasks, 'project', (task) => task.project_name || task.project, 'No project')
	if (groupBy === 'task_type') return byField(tasks, 'task_type', (task) => task.task_type, 'No type')
	if (groupBy === 'ob_module') return byField(tasks, 'ob_module', (task) => task.ob_module, 'No module')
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
	// A task with several people appears in each of their columns.
	const unassigned = { key: '', label: 'Unassigned', accent: 'bg-amber-500', defaults: {}, tasks: [] }
	const people = new Map()
	for (const task of tasks) {
		if (!task.assignees?.length) {
			unassigned.tasks.push(task)
			continue
		}
		for (const person of task.assignees) {
			if (!people.has(person.user)) {
				people.set(person.user, { key: person.user, label: person.full_name, person, accent: 'bg-blue-500', defaults: { assignee: person.user }, tasks: [] })
			}
			people.get(person.user).tasks.push(task)
		}
	}
	const columns = [...people.values()].sort((a, b) => a.label.localeCompare(b.label))
	return unassigned.tasks.length ? [unassigned, ...columns] : columns
}

function byPriority(tasks) {
	return Object.entries(PRIORITY_META)
		.map(([priority, info]) => ({
			key: priority,
			label: priority,
			accent: { red: 'bg-red-500', amber: 'bg-amber-500' }[info.tone] || 'bg-gray-400',
			defaults: { priority },
			tasks: tasks.filter((task) => (task.priority || 'Low') === priority),
		}))
		.filter((column) => column.tasks.length || column.key !== 'Low')
}

// Standup cards carry `reasons`, most pressing first: each sits under that one.
function byReason(tasks) {
	const accents = { red: 'bg-red-500', amber: 'bg-amber-500', blue: 'bg-blue-500' }
	return REASON_ORDER.map((key) => ({
		key,
		label: REASONS[key].title,
		accent: accents[REASONS[key].tone] || 'bg-gray-400',
		defaults: {},
		tasks: tasks.filter((task) => task.reasons?.[0] === key),
	})).filter((column) => column.tasks.length)
}

function bySize(tasks) {
	const columns = meta.task_sizes.map((size) => ({
		key: size.name,
		label: `${size.size} · ${size.estimate}`,
		accent: 'bg-blue-500',
		defaults: { task_size: size.name },
		tasks: tasks.filter((task) => task.task_size === size.name),
	}))
	const unsized = tasks.filter((task) => !task.task_size)
	return unsized.length ? [...columns, { key: '', label: 'No size', accent: 'bg-gray-300', defaults: {}, tasks: unsized }] : columns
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
