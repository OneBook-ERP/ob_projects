import { toast } from 'frappe-ui'

// Callers pass `icon: 'lucide-x'` or a red icon class for a failure.
export function showToast({ title, text, icon, iconClasses } = {}) {
	const failed = icon === 'lucide-x' || String(iconClasses || '').includes('text-ink-red')
	const options = text ? { description: escapeHtml(String(text)) } : undefined
	toast[failed ? 'error' : 'success'](escapeHtml(title || ''), options)
}

function escapeHtml(value) {
	return value.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
}
