import { ref } from 'vue'

const STORAGE_KEY = 'ob-projects-theme'

export const theme = ref('light')

export function initTheme() {
	let stored = null
	try {
		stored = localStorage.getItem(STORAGE_KEY)
	} catch {
		// Storage can be blocked; fall back to the OS preference.
	}
	applyTheme(stored || (window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'))
}

export function toggleTheme() {
	const next = theme.value === 'dark' ? 'light' : 'dark'
	applyTheme(next)
	try {
		localStorage.setItem(STORAGE_KEY, next)
	} catch {
		// Not persisted; the choice still applies for this visit.
	}
}

function applyTheme(value) {
	theme.value = value
	document.documentElement.setAttribute('data-theme', value)
	// Native scrollbars and form controls follow this, not the tokens.
	document.documentElement.style.colorScheme = value
}
