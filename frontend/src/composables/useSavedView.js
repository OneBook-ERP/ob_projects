import { nextTick, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { EMPTY_FILTERS } from '@/components/board/filters'
import { findView, useSavedViews } from '@/stores/views'

/**
 * Two halves of a pinned view, for a page that has a filter bar.
 *
 * `?view=<name>` in the URL means "show me that pin": its filters replace the
 * page's own, so opening a pin always lands on the same board. Changing a
 * filter by hand drops the marker — from then on it's just browsing again.
 */
export function useSavedView(prefs, { query = () => ({}) } = {}) {
	const route = useRoute()
	const router = useRouter()
	const views = useSavedViews()
	let applying = false

	async function apply(name) {
		const view = findView(name)
		if (!view) return
		applying = true
		Object.assign(prefs.filters, EMPTY_FILTERS, view.state.filters || {})
		if (view.state.view) prefs.view = view.state.view
		if (view.state.groupBy) prefs.groupBy = view.state.groupBy
		await nextTick()
		applying = false
	}

	watch(
		() => [route.query.view, views.loaded],
		([name, loaded]) => {
			if (name && loaded) apply(name)
		},
		{ immediate: true },
	)

	watch(
		() => ({ ...prefs.filters }),
		() => {
			if (applying || !route.query.view) return
			const { view: _pin, ...rest } = route.query
			router.replace({ path: route.path, query: rest })
		},
		{ deep: true },
	)

	return {
		currentState: () => ({
			filters: { ...prefs.filters },
			view: prefs.view,
			groupBy: prefs.groupBy,
			query: query(),
		}),
	}
}
