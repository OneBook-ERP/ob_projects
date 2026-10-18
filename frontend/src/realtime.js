import { onScopeDispose } from 'vue'
import { io } from 'socket.io-client'

// One in-app change bus, fed both by our own mutations and by the server's
// socket events, so a board refreshes the same way whoever made the change.
// 'day' is a person closing their own day — streaks and capacity read it.
// 'block' is time on someone's timeline, booked from here or from another app.
const listeners = { task: new Set(), project: new Set(), notification: new Set(), day: new Set(), block: new Set() }

export function emitChange(channel, name = null) {
	listeners[channel].forEach((listener) => listener(name))
}

export function onChange(channel, callback, { debounce = 250 } = {}) {
	let timer = null
	const listener = (name) => {
		clearTimeout(timer)
		timer = setTimeout(() => callback(name), debounce)
	}
	listeners[channel].add(listener)
	onScopeDispose(() => {
		listeners[channel].delete(listener)
		clearTimeout(timer)
	})
}

export function connectRealtime() {
	// Frappe only puts System Users in the site-wide room, so client users never
	// receive these events; refreshing on focus covers them.
	window.addEventListener('focus', () => {
		emitChange('task')
		emitChange('project')
		emitChange('notification')
		emitChange('day')
		emitChange('block')
	})

	const port = window.socketio_port
	const site = window.site_name
	if (!port || !site) return

	const { protocol, hostname } = window.location
	const origin = window.location.port ? `${protocol}//${hostname}:${port}` : `${protocol}//${hostname}`
	const socket = io(`${origin}/${site}`, { withCredentials: true, reconnectionAttempts: 5 })
	socket.on('ob_task_updated', (payload) => emitChange('task', payload?.name))
	socket.on('ob_project_updated', (payload) => emitChange('project', payload?.name))
	socket.on('ob_block_updated', (payload) => emitChange('block', payload?.name))
	// Frappe's own event, sent to the recipient whenever a Notification Log is created.
	socket.on('notification', () => emitChange('notification'))
}
