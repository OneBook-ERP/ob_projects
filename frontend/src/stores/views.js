import { reactive } from 'vue'
import { call, get } from '../api'

// Pinned views: a page plus the filters it was showing, kept in the sidebar.
export const savedViews = reactive({
	loaded: false,
	can_share: false,
	views: [],
})

let pending = null

export function useSavedViews() {
	if (!savedViews.loaded && !pending) reloadViews()
	return savedViews
}

export function reloadViews() {
	pending = get('ob_projects.api.views.get_saved_views')
		.then((result) => Object.assign(savedViews, result, { loaded: true }))
		.catch(() => null)
		.finally(() => {
			pending = null
		})
	return pending
}

export async function saveView(view) {
	Object.assign(savedViews, await call('ob_projects.api.views.save_view', view), { loaded: true })
	return savedViews
}

export async function deleteView(name) {
	Object.assign(savedViews, await call('ob_projects.api.views.delete_view', { name }), { loaded: true })
	return savedViews
}

export function findView(name) {
	return savedViews.views.find((view) => view.name === name) || null
}
