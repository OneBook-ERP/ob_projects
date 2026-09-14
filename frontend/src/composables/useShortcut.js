import { onScopeDispose } from 'vue'

/** Single-key shortcut that stays out of the way of typing and open dialogs. */
export function useShortcut(key, handler) {
	function onKeydown(event) {
		if (event.key !== key || event.defaultPrevented || event.metaKey || event.ctrlKey || event.altKey) return
		if (event.target.closest?.('input, textarea, select, [contenteditable="true"]')) return
		if (document.querySelector('[role="dialog"]:not(aside)')) return
		event.preventDefault()
		handler()
	}
	window.addEventListener('keydown', onKeydown)
	onScopeDispose(() => window.removeEventListener('keydown', onKeydown))
}
