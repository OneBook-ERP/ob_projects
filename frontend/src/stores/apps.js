import { h, reactive } from 'vue'
import { get } from '../api'
import { session } from './session'

// The other Frappe apps this person can open, for the switcher on the rail logo
// and the Apps submenu of the account menu (the same pair CRM and Helpdesk use).
export const apps = reactive({ loaded: false, items: [] })

const DESK = { name: 'frappe', title: 'Desk', route: '/desk', logo: '/assets/frappe/images/framework.png' }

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

/** Menu options that leave this app for another one, Desk first for those who can open it. */
export function appMenuOptions() {
	const others = apps.items.filter((app) => app.name !== 'ob_projects' && app.route !== '/ob-projects')
	return [...(session.can_open_desk ? [DESK] : []), ...others].map((app) => ({
		label: app.title,
		onClick: () => (window.location.href = app.route),
		slots: { prefix: () => h('img', { src: app.logo, alt: '', class: 'size-4 rounded-4 object-contain' }) },
	}))
}
