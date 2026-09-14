import { toast } from 'frappe-ui'

// frappe-ui 0.1.278 exposes `toast` as an object (toast.create), not a function.
// Calling it the old way — toast({ title, text }) — threw, which silently skipped
// whatever the caller did next (refreshing the panel, opening a new task).
export function showToast({ title, text, icon, iconClasses } = {}) {
	const failed = icon === 'x' || String(iconClasses || '').includes('text-ink-red')
	const heading = escapeHtml(title || '')
	toast.create({
		message: text ? `<strong>${heading}</strong> ${escapeHtml(String(text))}` : heading,
		type: failed ? 'error' : 'success',
	})
}

function escapeHtml(value) {
	return value.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
}
