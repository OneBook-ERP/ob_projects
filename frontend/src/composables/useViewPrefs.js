import { reactive, watch } from 'vue'

// Per-page board settings (view, grouping, filters) remembered in this browser.
export function useViewPrefs(key, defaults) {
	const storageKey = `ob-projects-view:${key}`
	let stored = {}
	try {
		stored = JSON.parse(localStorage.getItem(storageKey) || '{}')
	} catch {
		stored = {}
	}
	const prefs = reactive({ ...structuredClone(defaults), ...stored })
	watch(
		prefs,
		(value) => {
			try {
				localStorage.setItem(storageKey, JSON.stringify(value))
			} catch {
				// Not persisted; still applies for this visit.
			}
		},
		{ deep: true },
	)
	return prefs
}
