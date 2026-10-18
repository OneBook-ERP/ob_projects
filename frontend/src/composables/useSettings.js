import { reactive } from 'vue'

// Settings is a dialog over whatever page is open; `/settings?section=` opens it too (router.js).
export const settingsState = reactive({ open: false, tab: 'profile' })

export function openSettings(tab) {
	settingsState.tab = tab || 'profile'
	settingsState.open = true
}
