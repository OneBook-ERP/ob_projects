import { parseDate } from './dates'

export const SLOT_MINUTES = 30
// Blocks are as long as the task's size says, within these bounds.
export const MIN_DURATION = 15
export const MAX_DURATION = 8 * 60

export function minutesOfDay(date) {
	return date.getHours() * 60 + date.getMinutes()
}

export function atMinutes(isoDate, minutes) {
	const date = parseDate(isoDate)
	date.setHours(Math.floor(minutes / 60), minutes % 60, 0, 0)
	return date
}

export function snap(minutes, step = SLOT_MINUTES) {
	return Math.round(minutes / step) * step
}

/** A task's timed span, or null when it is planned for a day but has no start time. */
export function taskSpan(task) {
	if (!task.planned_start) return null
	const start = parseDate(task.planned_start)
	let end = task.planned_end ? parseDate(task.planned_end) : null
	if (!end || end <= start) end = new Date(start.getTime() + sizeDuration(task) * 60000)
	return { startMin: minutesOfDay(start), endMin: Math.min(24 * 60, minutesOfDay(start) + (end - start) / 60000) }
}

/**
 * Place overlapping spans in lanes so none are hidden. Spans in a cluster that
 * needs more than one lane are flagged `conflict` — for one person, double-booked.
 */
export function layoutLanes(items) {
	const sorted = [...items].sort((a, b) => a.startMin - b.startMin || b.endMin - a.endMin)
	const laid = []
	let cluster = []
	let clusterEnd = -1

	function place() {
		const laneEnds = []
		const placed = cluster.map((item) => {
			let lane = laneEnds.findIndex((end) => end <= item.startMin)
			if (lane === -1) lane = laneEnds.length
			laneEnds[lane] = item.endMin
			return { ...item, lane }
		})
		const conflict = laneEnds.length > 1
		laid.push(...placed.map((item) => ({ ...item, conflict })))
	}

	for (const item of sorted) {
		if (cluster.length && item.startMin >= clusterEnd) {
			place()
			cluster = []
		}
		cluster.push(item)
		clusterEnd = Math.max(clusterEnd, item.endMin)
	}
	if (cluster.length) place()
	return laid
}

export function laneCount(laid) {
	return Math.max(1, ...laid.map((item) => item.lane + 1))
}

/** Minutes covered by at least one span — overlaps count once. */
export function bookedMinutes(spans) {
	let total = 0
	let cursor = -1
	for (const span of [...spans].sort((a, b) => a.startMin - b.startMin)) {
		const start = Math.max(span.startMin, cursor)
		if (span.endMin > start) total += span.endMin - start
		cursor = Math.max(cursor, span.endMin)
	}
	return total
}

/** Gaps of at least `minMinutes` inside the working window, ignoring time already past. */
export function freeSlots(spans, dayStartMin, dayEndMin, { notBeforeMin = 0, minMinutes = SLOT_MINUTES } = {}) {
	const slots = []
	let cursor = Math.max(dayStartMin, snap(notBeforeMin + SLOT_MINUTES / 2))
	for (const span of [...spans].sort((a, b) => a.startMin - b.startMin)) {
		if (span.startMin - cursor >= minMinutes) slots.push({ startMin: cursor, endMin: Math.min(span.startMin, dayEndMin) })
		cursor = Math.max(cursor, span.endMin)
		if (cursor >= dayEndMin) break
	}
	if (dayEndMin - cursor >= minMinutes) slots.push({ startMin: cursor, endMin: dayEndMin })
	return slots.filter((slot) => slot.endMin - slot.startMin >= minMinutes)
}

export function loadTone(ratio) {
	if (ratio > 1) return 'red'
	if (ratio >= 0.75) return 'amber'
	return 'green'
}

export const LOAD_BAR = { green: 'bg-green-500', amber: 'bg-amber-500', red: 'bg-red-500' }

export function formatDuration(minutes) {
	const hours = Math.floor(minutes / 60)
	const rest = Math.round(minutes % 60)
	if (!hours) return `${rest}m`
	return rest ? `${hours}h ${rest}m` : `${hours}h`
}

export function clockLabel(minutes) {
	return new Date(2000, 0, 1, Math.floor(minutes / 60), minutes % 60).toLocaleTimeString(undefined, {
		hour: 'numeric',
		minute: '2-digit',
	})
}

export function timeOptions(startHour, endHour) {
	const options = []
	for (let minutes = startHour * 60; minutes <= endHour * 60; minutes += SLOT_MINUTES) {
		options.push({ label: clockLabel(minutes), value: minutes })
	}
	return options
}

export function weekDays(isoDate) {
	const date = parseDate(isoDate)
	const offset = (date.getDay() + 6) % 7
	date.setDate(date.getDate() - offset)
	return Array.from({ length: 7 }, (_, index) => {
		const day = new Date(date)
		day.setDate(date.getDate() + index)
		const pad = (n) => String(n).padStart(2, '0')
		return `${day.getFullYear()}-${pad(day.getMonth() + 1)}-${pad(day.getDate())}`
	})
}

/**
 * How long a slot a task should take. The task's size is the estimate people
 * already agreed on (XS is 15 minutes, XL four hours), so a dragged task books
 * exactly that. Sizes are editable in Settings, hence the guard rails: at least
 * a quarter of an hour, at most a full day. Unsized tasks fall back to an hour.
 */
export function sizeDuration(task, fallback = 60) {
	const minutes = task?.size_minutes || fallback
	return Math.min(MAX_DURATION, Math.max(MIN_DURATION, Math.round(minutes)))
}

/** The span of a task already on the timeline, in minutes, or its size if it has none. */
export function plannedDuration(task) {
	const span = taskSpan(task)
	return span ? span.endMin - span.startMin : sizeDuration(task)
}
