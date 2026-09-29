<template>
	<div class="flex h-screen bg-surface-white">
		<div class="hidden sm:flex">
			<Sidebar :header="{ title: 'OB Projects', subtitle: 'Delivery', logo: logoUrl, menuItems: appMenu }" :sections="sections">
				<template #sidebar-item="{ item, isCollapsed }">
					<div :class="item.pin && 'group relative'">
						<SidebarItem :label="item.label" :to="item.to" :is-active="item.isActive" :is-collapsed="isCollapsed" :on-click="item.onClick">
							<template #icon>
								<span class="relative">
									<Icon :icon="item.icon" class="size-4 text-ink-gray-6" />
									<span v-if="item.badge && isCollapsed" class="absolute -right-1 -top-1 size-2 rounded-full bg-red-500" aria-hidden="true" />
								</span>
							</template>
							<template v-if="item.badge" #suffix>
								<span class="rounded-full bg-surface-red-2 px-1.5 text-xs font-semibold tabular-nums text-ink-red-4" :aria-label="`${item.badge} unread`">
									{{ item.badge > 99 ? '99+' : item.badge }}
								</span>
							</template>
						</SidebarItem>
						<!-- A sibling, not a child: SidebarItem is itself a button. -->
						<button
							v-if="item.pin && !isCollapsed && (item.pin.is_mine || views.can_share)"
							type="button"
							class="absolute right-2 top-1/2 -translate-y-1/2 rounded p-1 text-ink-gray-5 opacity-0 transition-opacity hover:bg-surface-gray-3 hover:text-ink-gray-8 focus-visible:opacity-100 group-hover:opacity-100"
							:aria-label="`Edit pin ${item.label}`"
							@click="editPin(item.pin)"
						>
							<Icon icon="lucide-ellipsis" class="size-4" />
						</button>
					</div>
				</template>
				<template #footer-items>
					<TeamScope />
					<UserMenu />
				</template>
			</Sidebar>
		</div>

		<main class="flex min-w-0 flex-1 flex-col overflow-hidden pb-14 sm:pb-0">
			<router-view />
		</main>

		<nav class="fixed inset-x-0 bottom-0 z-20 flex border-t border-outline-gray-2 bg-surface-white sm:hidden" aria-label="Main">
			<router-link
				v-for="item in mobileItems"
				:key="item.to"
				:to="item.to"
				:class="['flex flex-1 flex-col items-center gap-0.5 py-2 text-xs', item.isActive ? 'text-ink-gray-9' : 'text-ink-gray-5']"
			>
				<Icon :icon="item.icon" class="size-5" />
				{{ item.label }}
			</router-link>
			<button type="button" class="relative flex flex-1 flex-col items-center gap-0.5 py-2 text-xs text-ink-gray-5" :aria-label="`Notifications, ${inbox.unread} unread`" @click="notificationsOpen = true">
				<Icon icon="bell" class="size-5" />
				<span v-if="inbox.unread" class="absolute right-[calc(50%-1.1rem)] top-1 rounded-full bg-red-500 px-1 text-2xs font-semibold leading-4 text-white">{{ inbox.unread > 9 ? '9+' : inbox.unread }}</span>
				Alerts
			</button>
		</nav>

		<TaskDrawer />
		<NewTaskDialog />
		<NewProjectDialog />
		<NewClientDialog />
		<AppCommandPalette />
		<NotificationsPanel v-model:open="notificationsOpen" />
		<SavedViewDialog v-if="editingPin" v-model:open="pinDialogOpen" :view="editingPin" :route="editingPin.route" :state="editingPin.state" />
	</div>
</template>

<script setup>
import { computed, ref } from 'vue'
import { useRoute } from 'vue-router'
import { Sidebar, SidebarItem } from 'frappe-ui'
import logoUrl from '@/assets/logo.svg'
import Icon from '@/components/Icon.vue'
import NewClientDialog from '@/components/create/NewClientDialog.vue'
import NewProjectDialog from '@/components/create/NewProjectDialog.vue'
import NewTaskDialog from '@/components/create/NewTaskDialog.vue'
import AppCommandPalette from '@/components/shell/AppCommandPalette.vue'
import NotificationsPanel from '@/components/shell/NotificationsPanel.vue'
import SavedViewDialog from '@/components/shell/SavedViewDialog.vue'
import TeamScope from '@/components/shell/TeamScope.vue'
import UserMenu from '@/components/shell/UserMenu.vue'
import TaskDrawer from '@/components/task/TaskDrawer.vue'
import { openCreateTask } from '@/composables/useCreate'
import { openPalette } from '@/composables/usePalette'
import { useShortcut } from '@/composables/useShortcut'
import { useApps } from '@/stores/apps'
import { useInbox } from '@/stores/notifications'
import { session } from '@/stores/session'
import { useSavedViews } from '@/stores/views'

const route = useRoute()
const notificationsOpen = ref(false)
const inbox = useInbox()
const apps = useApps()
const views = useSavedViews()

useShortcut('c', () => openCreateTask(defaultsForRoute()))

// Icon ids are lucide sprite ids (see frontend/src/components/Icon.vue), not
// feather names: lucide renamed some icons, e.g. 'home' -> 'house'.
const NAV = [
	{ label: 'Home', icon: 'house', to: '/' },
	{ label: 'My Day', icon: 'calendar', to: '/my-day' },
	{ label: 'My Tasks', icon: 'square-check', to: '/my-tasks' },
	{ label: 'Team', icon: 'chart-gantt', to: '/team' },
	{ label: 'Clients', icon: 'users', to: '/clients' },
	{ label: 'Modules', icon: 'layers', to: '/modules' },
	{ label: 'Review queue', icon: 'circle-check', to: '/owner-queue' },
	{ label: 'Pipeline', icon: 'trending-up', to: '/pipeline' },
	{ label: 'Standup', icon: 'activity', to: '/standup' },
	{ label: 'Reports', icon: 'chart-column', to: '/reports', managerOnly: true },
	{ label: 'Settings', icon: 'settings', to: '/settings' },
]

// Reports read across every project and person, so they are a System Manager's.
const navItems = computed(() =>
	NAV.filter((item) => !item.managerOnly || session.is_system_manager).map((item) => ({
		...item,
		isActive: route.path === item.to,
	})),
)
const mobileItems = computed(() => navItems.value.filter((item) => ['/', '/my-day', '/my-tasks', '/clients', '/owner-queue'].includes(item.to)))

// Other Frappe apps, plus Desk for anyone who can open it.
const appMenu = computed(() => [
	...apps.items
		.filter((app) => app.route !== '/ob-projects')
		.map((app) => ({ label: app.title, icon: 'grid', onClick: () => leaveTo(app.route) })),
	// /apps redirects to Desk in this Frappe version, so Desk is the one entry.
	...(session.can_open_desk ? [{ label: 'Desk', icon: 'layout', onClick: () => leaveTo('/app') }] : []),
])

const pins = computed(() =>
	views.views.map((view) => ({
		label: view.label,
		icon: view.icon,
		to: { path: view.route, query: { ...(view.state.query || {}), view: view.name } },
		isActive: route.query.view === view.name,
		pin: view,
	})),
)

const sections = computed(() => {
	const mine = pins.value.filter((item) => !item.pin.is_public)
	const shared = pins.value.filter((item) => item.pin.is_public)
	return [
		{
			label: '',
			items: [
				{ label: 'New task', icon: 'plus', onClick: () => openCreateTask(defaultsForRoute()) },
				{ label: 'Search', icon: 'search', onClick: openPalette },
				{ label: 'Notifications', icon: 'bell', onClick: () => (notificationsOpen.value = true), badge: inbox.unread },
			],
		},
		{ label: '', items: navItems.value },
		...(mine.length ? [{ label: 'Pinned', items: mine, collapsible: true }] : []),
		...(shared.length ? [{ label: 'Shared pins', items: shared, collapsible: true }] : []),
	]
})

const pinDialogOpen = ref(false)
const editingPin = ref(null)

function editPin(view) {
	editingPin.value = view
	pinDialogOpen.value = true
}

function leaveTo(path) {
	window.location.href = path
}

function defaultsForRoute() {
	if (route.path === '/my-tasks') return { assignee: session.user }
	if (route.path === '/clients' && route.query.customer) return { customer: route.query.customer }
	return {}
}
</script>
