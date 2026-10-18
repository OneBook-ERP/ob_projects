import { useViewPrefs } from './useViewPrefs'

// Shell layout choices, shared by the rail toggle and the layout that obeys it.
export const shell = useViewPrefs('shell', { sidebarHidden: false })

export function toggleSidebar() {
	shell.sidebarHidden = !shell.sidebarHidden
}
