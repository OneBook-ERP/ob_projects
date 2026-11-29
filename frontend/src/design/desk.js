// Links into Desk for System Managers, who correct there what the app does not edit.

export function deskUrl(doctype, name = null, filters = {}) {
	const slug = doctype.toLowerCase().replace(/ /g, '-')
	const path = name ? `/desk/${slug}/${encodeURIComponent(name)}` : `/desk/${slug}`
	const query = new URLSearchParams(filters).toString()
	return query ? `${path}?${query}` : path
}

export function openInDesk(doctype, name = null, filters = {}) {
	window.open(deskUrl(doctype, name, filters), '_blank', 'noopener')
}
