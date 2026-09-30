import { createRouter, createWebHistory } from 'vue-router'
import InternalLayout from './layouts/InternalLayout.vue'
import ClientLayout from './layouts/ClientLayout.vue'
import Home from './pages/Home.vue'
import MyDay from './pages/MyDay.vue'
import MyTasks from './pages/MyTasks.vue'
import Clients from './pages/Clients.vue'
import Modules from './pages/Modules.vue'
import Reports from './pages/Reports.vue'
import OwnerQueue from './pages/OwnerQueue.vue'
import Pipeline from './pages/Pipeline.vue'
import Standup from './pages/Standup.vue'
import Teams from './pages/Teams.vue'
import TeamSchedule from './pages/TeamSchedule.vue'
import Settings from './pages/Settings.vue'
import ClientTasks from './pages/ClientTasks.vue'
import ClientUAT from './pages/ClientUAT.vue'

const internalRoutes = [
	{
		path: '/',
		component: InternalLayout,
		children: [
			{ path: '', name: 'Home', component: Home },
			{ path: 'my-day', name: 'MyDay', component: MyDay },
			{ path: 'my-tasks', name: 'MyTasks', component: MyTasks },
			{ path: 'team', name: 'Teams', component: Teams },
			// A card on the Teams page opens its timeline; 'all' is every team at once.
			{ path: 'team/:team', name: 'Team', component: TeamSchedule },
			{ path: 'settings', name: 'Settings', component: Settings },
			{ path: 'clients', name: 'Clients', component: Clients },
			{ path: 'modules', name: 'Modules', component: Modules },
			{ path: 'owner-queue', name: 'OwnerQueue', component: OwnerQueue },
			{ path: 'pipeline', name: 'Pipeline', component: Pipeline },
			{ path: 'reports', name: 'Reports', component: Reports },
			{ path: 'standup', name: 'Standup', component: Standup },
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
	return createRouter({
		history: createWebHistory('/ob-projects'),
		routes: isInternal ? internalRoutes : clientRoutes,
	})
}
