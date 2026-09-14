<template>
	<div class="flex h-screen flex-col bg-surface-white">
		<header class="flex flex-wrap items-center gap-x-4 gap-y-2 border-b border-outline-gray-2 px-4 py-2 sm:px-6">
			<div class="flex items-center gap-2">
				<span class="font-semibold text-ink-gray-9">OB Projects</span>
				<Badge v-if="clientLabel" :label="clientLabel" theme="blue" variant="subtle" />
			</div>
			<nav class="order-3 flex w-full gap-1 sm:order-none sm:w-auto" aria-label="Main">
				<Button
					v-for="item in navItems"
					:key="item.route"
					:label="item.label"
					:route="item.route"
					:variant="route.path === item.route ? 'subtle' : 'ghost'"
				>
					<template #prefix>
						<Icon :icon="item.icon" class="size-4" />
					</template>
				</Button>
			</nav>
			<div class="ml-auto flex items-center gap-2">
				<button
					type="button"
					class="relative grid size-8 place-items-center rounded-md text-ink-gray-6 hover:bg-surface-gray-2 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
					:aria-label="`Notifications, ${inbox.unread} unread`"
					@click="notificationsOpen = true"
				>
					<Icon icon="bell" class="size-5" />
					<span v-if="inbox.unread" class="absolute -right-0.5 -top-0.5 rounded-full bg-red-500 px-1 text-[10px] font-semibold leading-4 text-white">{{ inbox.unread > 9 ? '9+' : inbox.unread }}</span>
				</button>
				<UserMenu collapsed />
			</div>
		</header>
		<main class="flex min-h-0 flex-1 flex-col overflow-hidden">
			<EmptyState
				v-if="!session.customer"
				icon="building-2"
				title="Your account isn't linked to a client yet"
				message="Ask your project contact to add your email to your company's contacts, then reload this page."
			/>
			<router-view v-else />
		</main>
		<TaskDrawer />
		<NotificationsPanel v-model:open="notificationsOpen" />
	</div>
</template>

<script setup>
import { computed, ref } from 'vue'
import { useRoute } from 'vue-router'
import { Badge, Button } from 'frappe-ui'
import Icon from '@/components/Icon.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import NotificationsPanel from '@/components/shell/NotificationsPanel.vue'
import UserMenu from '@/components/shell/UserMenu.vue'
import TaskDrawer from '@/components/task/TaskDrawer.vue'
import { useInbox } from '@/stores/notifications'
import { session } from '@/stores/session'

const route = useRoute()
const notificationsOpen = ref(false)
const inbox = useInbox()

const navItems = [
	{ label: 'Tasks', icon: 'square-check', route: '/' },
	{ label: 'Approvals', icon: 'clipboard-check', route: '/uat' },
]

const clientLabel = computed(() => session.customer_short_name || session.customer_name)
</script>
