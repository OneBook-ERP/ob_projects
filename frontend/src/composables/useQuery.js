import { computed, reactive, ref, shallowRef, watch } from 'vue'
import { get } from '../api'

/**
 * Reactive GET against a whitelisted method, given as a string or as a function
 * for a screen that switches between several. Refetches when either changes,
 * keeps the last good data while refetching the same method (so boards never
 * flash empty), and
 * exposes one `status` — 'loading' | 'error' | 'ready' — for the page to branch on.
 */
export function useQuery(method, params = () => ({}), { enabled = () => true, initialData = null } = {}) {
	const data = shallowRef(initialData)
	const error = ref(null)
	const loading = ref(false)
	const loaded = ref(false)
	let latestRequest = 0
	const path = () => (typeof method === 'function' ? method() : method)

	let dataPath = null

	async function reload() {
		if (!enabled()) return
		const requestId = ++latestRequest
		// Another method's data has another shape, so it is dropped rather than kept on screen.
		if (dataPath && dataPath !== path()) {
			data.value = initialData
			loaded.value = false
		}
		loading.value = true
		try {
			const result = await get(path(), params())
			if (requestId !== latestRequest) return
			data.value = result
			dataPath = path()
			error.value = null
			loaded.value = true
		} catch (e) {
			if (requestId !== latestRequest) return
			error.value = e
		} finally {
			if (requestId === latestRequest) loading.value = false
		}
	}

	function setData(updater) {
		data.value = typeof updater === 'function' ? updater(data.value) : updater
	}

	watch(() => [enabled(), path(), JSON.stringify(params())], reload, { immediate: true })

	const status = computed(() => {
		if (!enabled()) return 'idle'
		if (loaded.value) return 'ready'
		return error.value ? 'error' : 'loading'
	})

	return reactive({ data, error, loading, loaded, status, reload, setData })
}
