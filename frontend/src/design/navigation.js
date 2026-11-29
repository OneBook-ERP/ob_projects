// The app's top-level sections. Each one is a rail item, and its groups are the
// sidebar beside it. A route names its section in `meta.section` (router.js).
export const SECTIONS = [
	{
		key: 'work',
		label: 'My work',
		icon: 'lucide-house',
		route: '/',
		groups: [
			{
				items: [
					{ label: 'Home', icon: 'lucide-house', route: '/' },
					{ label: 'My Day', icon: 'lucide-calendar', route: '/my-day' },
					{ label: 'My Tasks', icon: 'lucide-square-check', route: '/my-tasks' },
					{ label: 'My Week', icon: 'lucide-calendar-range', route: '/week' },
					{ label: 'Review queue', icon: 'lucide-circle-check', route: '/owner-queue' },
				],
			},
		],
	},
	{
		key: 'team',
		label: 'Team',
		icon: 'lucide-users-round',
		route: '/team',
		groups: [
			{
				items: [
					{ label: 'Teams', icon: 'lucide-layout-grid', route: '/team' },
					{ label: 'Standup', icon: 'lucide-activity', route: '/standup' },
					// Attendance is managers' and HR's; `can` names the session flag that shows it.
					{ label: 'Attendance', icon: 'lucide-user-check', route: '/attendance', can: 'can_see_attendance' },
				],
			},
			// Filled from the teams store: one timeline per team.
			{ label: 'Schedules', key: 'schedules', items: [] },
		],
	},
	{
		key: 'delivery',
		label: 'Delivery',
		icon: 'lucide-briefcase',
		route: '/pipeline',
		groups: [
			{
				items: [
					{ label: 'Pipeline', icon: 'lucide-trending-up', route: '/pipeline' },
					{ label: 'Projects', icon: 'lucide-folder-kanban', route: '/projects' },
					{ label: 'Clients', icon: 'lucide-building-2', route: '/clients' },
					{ label: 'Modules', icon: 'lucide-layers', route: '/modules' },
				],
			},
		],
	},
	{
		key: 'reports',
		label: 'Reports',
		icon: 'lucide-chart-column',
		route: '/reports',
		// Reports read across every project and person, so they are a System Manager's.
		managerOnly: true,
		groups: [
			{
				items: [
					{ label: 'Delivery', icon: 'lucide-briefcase', route: { path: '/reports', query: { report: 'delivery' } } },
					{ label: 'People', icon: 'lucide-users', route: { path: '/reports', query: { report: 'people' } } },
					{ label: 'Tasks', icon: 'lucide-list-checks', route: { path: '/reports', query: { report: 'tasks' } } },
					{ label: 'Contribution', icon: 'lucide-chart-pie', route: '/contribution' },
				],
			},
		],
	},
]

/** Whether `route` is the page a nav item points at, query included. A detail page
 * names the list it belongs to in `meta.navPath`. */
export function isRouteActive(route, target) {
	const path = typeof target === 'string' ? target : target.path
	if ((route.meta.navPath || route.path) !== path) return false
	const query = typeof target === 'string' ? {} : target.query || {}
	return Object.entries(query).every(([key, value]) => route.query[key] === value)
}
