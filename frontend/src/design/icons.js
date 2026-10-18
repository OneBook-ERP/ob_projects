// Saved views and streak milestones store bare lucide names such as `bookmark`.
// frappe-ui draws `lucide-*` classes, which Tailwind only emits for names it
// finds in source, so every stored name the app offers is listed here.
export const SAVED_VIEW_ICONS = [
	'lucide-bookmark',
	'lucide-star',
	'lucide-funnel',
	'lucide-flag',
	'lucide-square-check',
	'lucide-users',
	'lucide-building-2',
	'lucide-layers',
	'lucide-circle-alert',
	'lucide-calendar',
]
// Milestone defaults from setup_defaults.py: lucide-trophy, lucide-party-popper.

export function storedIcon(name, fallback) {
	if (!name) return fallback
	return name.startsWith('lucide-') ? name : `lucide-${name}`
}
