// Date helpers. Server datetimes arrive as "YYYY-MM-DD HH:mm:ss" in site time,
// which is also what the people using this app live in, so they are read as
// local time rather than UTC.

const DAY_MS = 24 * 60 * 60 * 1000

export function parseDate(value) {
	if (!value) return null
	if (value instanceof Date) return value
	const [datePart, timePart = '00:00:00'] = String(value).split(/[ T]/)
	const [year, month, day] = datePart.split('-').map(Number)
	const [hour = 0, minute = 0, second = 0] = timePart.split(':').map(Number)
	return new Date(year, month - 1, day, hour, minute, second)
}

export function toISODate(date) {
	const pad = (n) => String(n).padStart(2, '0')
	return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`
}

export function toISODateTime(date) {
	const pad = (n) => String(n).padStart(2, '0')
	return `${toISODate(date)} ${pad(date.getHours())}:${pad(date.getMinutes())}:00`
}

export function todayISO() {
	return toISODate(new Date())
}

export function addDays(isoDate, days) {
	const date = parseDate(isoDate)
	date.setDate(date.getDate() + days)
	return toISODate(date)
}

export function dayDiff(value) {
	const date = parseDate(value)
	if (!date) return null
	const start = parseDate(todayISO())
	const target = parseDate(toISODate(date))
	return Math.round((target - start) / DAY_MS)
}

export function formatDate(value, options = { day: 'numeric', month: 'short' }) {
	const date = parseDate(value)
	return date ? date.toLocaleDateString(undefined, options) : ''
}

export function formatTime(value) {
	const date = parseDate(value)
	return date ? date.toLocaleTimeString(undefined, { hour: 'numeric', minute: '2-digit' }) : ''
}

export function formatDateTime(value) {
	const date = parseDate(value)
	if (!date) return ''
	return `${formatDate(date)}, ${formatTime(date)}`
}

export function timeAgo(value) {
	const date = parseDate(value)
	if (!date) return ''
	const seconds = Math.round((Date.now() - date) / 1000)
	if (seconds < 60) return 'just now'
	const minutes = Math.round(seconds / 60)
	if (minutes < 60) return `${minutes}m ago`
	const hours = Math.round(minutes / 60)
	if (hours < 24) return `${hours}h ago`
	const days = Math.round(hours / 24)
	if (days < 7) return `${days}d ago`
	return formatDate(date)
}

/** How a due date should read on a card: label plus a tone from design/tones.js. */
export function dueInfo(value, { done = false } = {}) {
	const diff = dayDiff(value)
	if (diff === null) return null
	const title = `Due ${formatDate(value, { weekday: 'short', day: 'numeric', month: 'short', year: 'numeric' })}`
	if (done) return { label: formatDate(value), tone: 'gray', title }
	if (diff < 0) return { label: diff === -1 ? '1 day late' : `${-diff} days late`, tone: 'red', title }
	if (diff === 0) return { label: 'Due today', tone: 'amber', title }
	if (diff === 1) return { label: 'Due tomorrow', tone: 'amber', title }
	if (diff < 7) return { label: `Due ${formatDate(value, { weekday: 'short' })}`, tone: 'gray', title }
	return { label: `Due ${formatDate(value)}`, tone: 'gray', title }
}

/** Bucket used by the "Group by: Due" board. */
export function dueBucket(value) {
	const diff = dayDiff(value)
	if (diff === null) return 'No due date'
	if (diff < 0) return 'Overdue'
	if (diff === 0) return 'Today'
	if (diff < 7) return 'This week'
	return 'Later'
}
