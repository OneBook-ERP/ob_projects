import { onScopeDispose, ref } from 'vue'
import { todayISO } from '../design/dates'

/** Current time and date, refreshed every minute and when the window regains focus. */
export function useNow() {
	const now = ref(new Date())
	const today = ref(todayISO())
	const tick = () => {
		now.value = new Date()
		today.value = todayISO()
	}
	const timer = setInterval(tick, 60 * 1000)
	window.addEventListener('focus', tick)
	onScopeDispose(() => {
		clearInterval(timer)
		window.removeEventListener('focus', tick)
	})
	return { now, today }
}
