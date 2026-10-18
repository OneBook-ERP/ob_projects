<template>
	<MobileShell v-if="isMobile">
		<router-view />
		<template #nav>
			<MobileNav>
				<MobileNavItem v-for="item in MOBILE_NAV" :key="item.route" :label="item.label" :icon="item.icon" :route="item.route" :active="route.path === item.route" />
				<MobileNavItem label="Alerts" :active="notificationsOpen" @click="notificationsOpen = true">
					<span class="relative flex">
						<Icon icon="lucide-bell" class="size-5" />
						<span v-if="inbox.unread" class="absolute -right-2 -top-1 rounded-full bg-surface-red-6 px-1 text-2xs-semibold leading-4 text-ink-base">{{ inbox.unread > 9 ? '9+' : inbox.unread }}</span>
					</span>
				</MobileNavItem>
				<MobileNavItem label="Menu" icon="lucide-menu" :active="menuOpen || !inBar" @click="menuOpen = true" />
			</MobileNav>
		</template>
	</MobileShell>
	<MobileMenu v-if="isMobile" v-model:open="menuOpen" />

	<!-- Pages own their scrolling: boards and timelines scroll by column, not as one page. -->
	<DesktopShell v-else :scroll="false" class="h-screen bg-surface-base">
		<template #rail>
			<AppRail @create="openCreateTask(defaultsForRoute())" @notifications="notificationsOpen = true" />
		</template>
		<template #sidebar>
			<AppSidebar v-if="!shell.sidebarHidden" />
		</template>
		<router-view />
	</DesktopShell>

	<TaskDrawer />
	<NewTaskDialog />
	<NewProjectDialog />
	<NewClientDialog />
	<AppCommandPalette />
	<NotificationsPanel v-model:open="notificationsOpen" :beside-rail="!isMobile" />
	<AppSettings />
</template>

<script setup>
import { computed, ref } from 'vue'
import { useRoute } from 'vue-router'
import { DesktopShell, Icon, MobileNav, MobileNavItem, MobileShell } from 'frappe-ui'
import AppSettings from '@/components/Settings/AppSettings.vue'
import NewClientDialog from '@/components/create/NewClientDialog.vue'
import NewProjectDialog from '@/components/create/NewProjectDialog.vue'
import NewTaskDialog from '@/components/create/NewTaskDialog.vue'
import AppCommandPalette from '@/components/shell/AppCommandPalette.vue'
import AppRail from '@/components/shell/AppRail.vue'
import AppSidebar from '@/components/shell/AppSidebar.vue'
import MobileMenu from '@/components/shell/MobileMenu.vue'
import NotificationsPanel from '@/components/shell/NotificationsPanel.vue'
import TaskDrawer from '@/components/task/TaskDrawer.vue'
import { openCreateTask } from '@/composables/useCreate'
import { useMediaQuery } from '@/composables/useMediaQuery'
import { shell } from '@/composables/useShell'
import { useShortcut } from '@/composables/useShortcut'
import { useInbox } from '@/stores/notifications'
import { session } from '@/stores/session'

const MOBILE_NAV = [
	{ label: 'Home', icon: 'lucide-house', route: '/' },
	{ label: 'My Day', icon: 'lucide-calendar', route: '/my-day' },
	{ label: 'My Tasks', icon: 'lucide-square-check', route: '/my-tasks' },
]

const route = useRoute()
const inbox = useInbox()
const notificationsOpen = ref(false)
// Everything the bottom bar has no room for: every section, other apps and the account.
const menuOpen = ref(false)
const inBar = computed(() => MOBILE_NAV.some((item) => item.route === route.path))
// frappe-ui ships one shell per navigation model, so the layout picks one at the `sm` breakpoint.
const isMobile = useMediaQuery('(max-width: 639px)')

useShortcut('c', () => openCreateTask(defaultsForRoute()))

function defaultsForRoute() {
	if (route.path === '/my-tasks') return { assignee: session.user }
	if (route.path === '/clients' && route.query.customer) return { customer: route.query.customer }
	return {}
}
</script>
