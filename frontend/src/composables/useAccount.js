import { computed } from 'vue'
import { session } from '@/stores/session'

/** What sits under a person's name: their login, or for a client, whose portal this is. */
export const accountSubtitle = computed(() =>
	session.is_internal ? session.user : session.customer_short_name || session.customer_name || session.user,
)

export async function logout() {
	// logout is a v1-only special route in Frappe's request handler.
	await fetch('/api/method/logout', {
		method: 'POST',
		credentials: 'same-origin',
		headers: { 'X-Frappe-CSRF-Token': window.csrf_token },
	}).catch(() => null)
	window.location.href = '/login'
}
