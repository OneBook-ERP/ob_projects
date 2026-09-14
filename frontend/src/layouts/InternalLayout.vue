<template>
	<div class="flex h-screen bg-surface-white">
		<div class="hidden sm:flex">
			<Sidebar :header="{ title: 'OB Projects' }" :sections="sections">
				<template #sidebar-item="{ item, isCollapsed }">
					<SidebarItem :label="item.label" :to="item.to" :is-active="item.isActive" :is-collapsed="isCollapsed" :on-click="item.onClick">
						<template #icon>
							<span class="relative">
								<Icon :icon="item.icon" class="size-4 text-ink-gray-6" />
								<span v-if="item.badge && isCollapsed" class="absolute -right-1 -top-1 size-2 rounded-full bg-red-500" aria-hidden="true" />
							</span>
						</template>
						<template v-if="item.badge" #suffix>
							<span class="rounded-full bg-surface-red-2 px-1.5 text-[11px] font-semibold tabular-nums text-ink-red-4" :aria-label="`${item.badge} unread`">
								{{ item.badge > 99 ? '99+' : item.badge }}
							</span>
						</template>
					</SidebarItem>
				</template>
				<template #footer-items>
					<UserMenu @open-settings="settingsOpen = true" />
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
				:class="['flex flex-1 flex-col items-center gap-0.5 py-2 text-[11px]', item.isActive ? 'text-ink-gray-9' : 'text-ink-gray-5']"
			>
				<Icon :icon="item.icon" class="size-5" />
				{{ item.label }}
			</router-link>
			<button type="button" class="relative flex flex-1 flex-col items-center gap-0.5 py-2 text-[11px] text-ink-gray-5" :aria-label="`Notifications, ${inbox.unread} unread`" @click="notificationsOpen = true">
				<Icon icon="bell" class="size-5" />
				<span v-if="inbox.unread" class="absolute right-[calc(50%-1.1rem)] top-1 rounded-full bg-red-500 px-1 text-[10px] font-semibold leading-4 text-white">{{ inbox.unread > 9 ? '9+' : inbox.unread }}</span>
				Alerts
			</button>
		</nav>

		<TaskDrawer />
		<NewTaskDialog />
		<NewProjectDialog />
		<NewClientDialog />
		<AppCommandPalette />
		<NotificationsPanel v-model:open="notificationsOpen" />
		<SettingsDialog v-model:open="settingsOpen" />
	</div>
</template>

<script setup>
import { computed, ref } from 'vue'
import { useRoute } from 'vue-router'
import { Sidebar, SidebarItem } from 'frappe-ui'
import Icon from '@/components/Icon.vue'
import SettingsDialog from '@/components/Settings/SettingsDialog.vue'
import NewClientDialog from '@/components/create/NewClientDialog.vue'
import NewProjectDialog from '@/components/create/NewProjectDialog.vue'
import NewTaskDialog from '@/components/create/NewTaskDialog.vue'
import AppCommandPalette from '@/components/shell/AppCommandPalette.vue'
import NotificationsPanel from '@/components/shell/NotificationsPanel.vue'
import UserMenu from '@/components/shell/UserMenu.vue'
import TaskDrawer from '@/components/task/TaskDrawer.vue'
import { openCreateTask } from '@/composables/useCreate'
import { openPalette } from '@/composables/usePalette'
import { useShortcut } from '@/composables/useShortcut'
import { useInbox } from '@/stores/notifications'
import { session } from '@/stores/session'

const route = useRoute()
const settingsOpen = ref(false)
const notificationsOpen = ref(false)
const inbox = useInbox()

useShortcut('c', () => openCreateTask(defaultsForRoute()))

// Icon ids are lucide sprite ids (see frontend/src/components/Icon.vue), not
// feather names: lucide renamed some icons, e.g. 'home' -> 'house'.
const NAV = [
	{ label: 'Home', icon: 'house', to: '/' },
	{ label: 'My Day', icon: 'calendar', to: '/my-day' },
	{ label: 'My Tasks', icon: 'square-check', to: '/my-tasks' },
	{ label: 'Team', icon: 'chart-gantt', to: '/team' },
	{ label: 'Clients', icon: 'users', to: '/clients' },
	{ label: 'Review queue', icon: 'circle-check', to: '/owner-queue' },
	{ label: 'Pipeline', icon: 'trending-up', to: '/pipeline' },
	{ label: 'Standup', icon: 'activity', to: '/standup' },
]

const navItems = computed(() => NAV.map((item) => ({ ...item, isActive: route.path === item.to })))
const mobileItems = computed(() => navItems.value.filter((item) => ['/', '/my-day', '/my-tasks', '/clients', '/owner-queue'].includes(item.to)))

const sections = computed(() => [
	{
		label: '',
		items: [
			{ label: 'New task', icon: 'plus', onClick: () => openCreateTask(defaultsForRoute()) },
			{ label: 'Search', icon: 'search', onClick: openPalette },
			{ label: 'Notifications', icon: 'bell', onClick: () => (notificationsOpen.value = true), badge: inbox.unread },
		],
	},
	{ label: '', items: navItems.value },
])

function defaultsForRoute() {
	if (route.path === '/my-tasks') return { assignee: session.user }
	if (route.path === '/clients' && route.query.customer) return { customer: route.query.customer }
	return {}
}
</script>
