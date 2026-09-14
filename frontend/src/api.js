// All server calls go through here: /api/v2/method/<dotted.path>, results read
// from `data`, errors surfaced as ApiError with a message a person can act on.

export class ApiError extends Error {
	constructor(message, { type, status } = {}) {
		super(message)
		this.name = 'ApiError'
		this.type = type
		this.status = status
	}
}

export function get(method, params = {}) {
	const query = encodeParams(params)
	return request(`/api/v2/method/${method}${query ? `?${query}` : ''}`, { method: 'GET' })
}

export function call(method, params = {}) {
	return request(`/api/v2/method/${method}`, {
		method: 'POST',
		headers: { 'Content-Type': 'application/json' },
		body: JSON.stringify(params),
	})
}

async function request(url, init) {
	let response
	try {
		response = await fetch(url, {
			credentials: 'same-origin',
			...init,
			headers: { Accept: 'application/json', ...csrfHeader(), ...init.headers },
		})
	} catch {
		throw new ApiError("Can't reach the server. Check your connection and try again.")
	}

	const body = await response.json().catch(() => ({}))
	if (!response.ok || body.errors) {
		throw new ApiError(errorMessage(body, response.status), {
			type: body.errors?.[0]?.type,
			status: response.status,
		})
	}
	return body.data
}

function csrfHeader() {
	const token = window.csrf_token
	return token && token !== '{{ csrf_token }}' ? { 'X-Frappe-CSRF-Token': token } : {}
}

function encodeParams(params) {
	const search = new URLSearchParams()
	for (const [key, value] of Object.entries(params || {})) {
		if (value === undefined || value === null || value === '') continue
		search.set(key, typeof value === 'object' ? JSON.stringify(value) : String(value))
	}
	return search.toString()
}

function errorMessage(body, status) {
	const text = stripHtml(body.errors?.[0]?.message || '')
	if (text) return text
	if (status === 403) return "You don't have permission to do that."
	if (status === 404) return 'That record no longer exists.'
	return 'Something went wrong on the server. Try again.'
}

function stripHtml(html) {
	const element = document.createElement('div')
	element.innerHTML = html
	return (element.textContent || '').trim()
}
