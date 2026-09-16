import { reactive } from 'vue'
import { get } from '../api'

// The other Frappe apps this person can open, for the switcher in the sidebar header.
export const apps = reactive({ loaded: false, items: [] })

let pending = null

export function useApps() {
	if (!apps.loaded && !pending) {
		pending = get('frappe.apps.get_apps')
			.then((items) => Object.assign(apps, { items: items || [], loaded: true }))
			.catch(() => Object.assign(apps, { loaded: true }))
			.finally(() => {
				pending = null
			})
	}
	return apps
}
