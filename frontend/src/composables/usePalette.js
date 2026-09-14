import { reactive } from 'vue'

export const paletteState = reactive({ open: false })

export function openPalette() {
	paletteState.open = true
}
