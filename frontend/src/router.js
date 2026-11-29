import { createRouter, createWebHistory } from 'vue-router'
import InternalLayout from './layouts/InternalLayout.vue'
import ClientLayout from './layouts/ClientLayout.vue'
import Home from './pages/Home.vue'
import MyDay from './pages/MyDay.vue'
import MyTasks from './pages/MyTasks.vue'
import Clients from './pages/Clients.vue'
import Modules from './pages/Modules.vue'
import Reports from './pages/Reports.vue'
import Contribution from './pages/Contribution.vue'
import OwnerQueue from './pages/OwnerQueue.vue'
import Pipeline from './pages/Pipeline.vue'
import Projects from './pages/Projects.vue'
import ProjectBoard from './pages/ProjectBoard.vue'
import Standup from './pages/Standup.vue'
import Attendance from './pages/Attendance.vue'
import MyWeek from './pages/MyWeek.vue'
import Teams from './pages/Teams.vue'
import TeamSchedule from './pages/TeamSchedule.vue'
import ClientTasks from './pages/ClientTasks.vue'
import ClientUAT from './pages/ClientUAT.vue'
import { openSettings } from './composables/useSettings'

const internalRoutes = [
	{
		path: '/',
		component: InternalLayout,
		children: [
			{ path: '', name: 'Home', component: Home, meta: { section: 'work' } },
			{ path: 'my-day', name: 'MyDay', component: MyDay, meta: { section: 'work' } },
			{ path: 'my-tasks', name: 'MyTasks', component: MyTasks, meta: { section: 'work' } },
			{ path: 'week', name: 'MyWeek', component: MyWeek, meta: { section: 'work' } },
			{ path: 'team', name: 'Teams', component: Teams, meta: { section: 'team' } },
			// A card on the Teams page opens its timeline; 'all' is every team at once.
			{ path: 'team/:team', name: 'Team', component: TeamSchedule, meta: { section: 'team' } },
			{ path: 'clients', name: 'Clients', component: Clients, meta: { section: 'delivery' } },
			{ path: 'modules', name: 'Modules', component: Modules, meta: { section: 'delivery' } },
			{ path: 'owner-queue', name: 'OwnerQueue', component: OwnerQueue, meta: { section: 'work' } },
			{ path: 'pipeline', name: 'Pipeline', component: Pipeline, meta: { section: 'delivery' } },
			{ path: 'projects', name: 'Projects', component: Projects, meta: { section: 'delivery' } },
			{ path: 'projects/:project', name: 'Project', component: ProjectBoard, meta: { section: 'delivery', navPath: '/projects' } },
			{ path: 'reports', name: 'Reports', component: Reports, meta: { section: 'reports' } },
			{ path: 'contribution', name: 'Contribution', component: Contribution, meta: { section: 'reports' } },
			{ path: 'standup', name: 'Standup', component: Standup, meta: { section: 'team' } },
			{ path: 'attendance', name: 'Attendance', component: Attendance, meta: { section: 'team' } },
			// Never rendered: the guard below turns it into the settings dialog.
			{ path: 'settings', name: 'Settings', component: Home },
			{ path: '/:pathMatch(.*)*', redirect: '/' },
		],
	},
]

const clientRoutes = [
	{
		path: '/',
		component: ClientLayout,
		children: [
			{ path: '', name: 'ClientTasks', component: ClientTasks },
			{ path: 'uat', name: 'ClientUAT', component: ClientUAT },
			{ path: '/:pathMatch(.*)*', redirect: '/' },
		],
	},
]

export function createAppRouter(isInternal) {
	const router = createRouter({
		history: createWebHistory('/ob-projects'),
		routes: isInternal ? internalRoutes : clientRoutes,
	})
	// Settings is a dialog, not a page: `/settings?section=teams` opens it over the
	// current page, or over Home when the link is the first thing opened.
	router.beforeEach((to, from) => {
		if (to.name !== 'Settings') return true
		openSettings(to.query.section)
		return from.matched.length ? false : '/'
	})
	return router
}
