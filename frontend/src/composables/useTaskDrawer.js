import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'

// The open task lives in the URL (?task=TASK-0001): deep-linkable, and one
// history entry, so browser Back closes the drawer.
export function useTaskDrawer() {
	const route = useRoute()
	const router = useRouter()

	const taskName = computed(() => route.query.task || null)

	function openTask(name) {
		router.push({ query: { ...route.query, task: name } })
	}

	function closeTask() {
		const { task, ...rest } = route.query
		const back = window.history.state?.back
		const previous = back ? router.resolve(back) : null
		if (previous && previous.path === route.path && !previous.query.task) {
			router.back()
		} else {
			router.replace({ query: rest })
		}
	}

	return { taskName, openTask, closeTask }
}
