import { reactive } from 'vue'
import { showToast } from '@/utils/toast'

import { call, get } from '../api'
import { onChange } from '../realtime'

// The signed-in user's Frappe Notification Log, shared by the bell, the panel and toasts.
export const inbox = reactive({ items: [], unread: 0, loaded: false, error: null })

export async function loadInbox() {
	try {
		const result = await get('ob_projects.api.notifications.get_notifications', { limit: 50 })
		Object.assign(inbox, { items: result.items, unread: result.unread, loaded: true, error: null })
	} catch (error) {
		inbox.error = error
	}
}

/** Load once and keep live: Frappe publishes `notification` to the recipient when a log is created. */
export function useInbox() {
	if (!inbox.loaded) loadInbox()
	onChange('notification', async () => {
		const known = new Set(inbox.items.map((item) => item.name))
		const hadLoaded = inbox.loaded
		await loadInbox()
		const fresh = inbox.items.filter((item) => !item.read && !known.has(item.name))
		if (hadLoaded && fresh.length) {
			showToast({ title: fresh.length === 1 ? fresh[0].text : `${fresh.length} new notifications`, icon: 'lucide-bell' })
		}
	})
	return inbox
}

export async function markRead(names) {
	const unread = inbox.items.filter((item) => names.includes(item.name) && !item.read)
	if (!unread.length) return
	unread.forEach((item) => (item.read = 1))
	inbox.unread = Math.max(0, inbox.unread - unread.length)
	try {
		inbox.unread = (await call('ob_projects.api.notifications.mark_notifications_read', { names })).unread
	} catch {
		await loadInbox()
	}
}

export async function markAllRead() {
	inbox.items.forEach((item) => (item.read = 1))
	inbox.unread = 0
	try {
		await call('ob_projects.api.notifications.mark_all_notifications_read')
	} catch (error) {
		showToast({ title: "Couldn't mark notifications as read", text: error.message, icon: 'lucide-x', iconClasses: 'text-ink-red-7' })
		await loadInbox()
	}
}
