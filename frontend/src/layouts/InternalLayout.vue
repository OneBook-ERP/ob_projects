<template>
	<div class="flex h-screen">
		<Sidebar
			:header="{ title: 'OB Projects' }"
			:sections="[{ label: '', items: navItems }]"
		>
			<template #sidebar-item="{ item, isCollapsed }">
				<SidebarItem
					:label="item.label"
					:to="item.to"
					:isActive="item.isActive"
					:isCollapsed="isCollapsed"
				>
					<template #icon>
						<FeatherIcon :name="item.icon" class="size-4 text-ink-gray-6" />
					</template>
				</SidebarItem>
			</template>
			<template #footer-items>
				<Avatar label="U" size="md" class="mx-2" />
			</template>
		</Sidebar>
		<main class="flex-1 overflow-auto">
			<router-view />
		</main>
	</div>
</template>

<script setup>
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { Sidebar, SidebarItem, Avatar, FeatherIcon } from 'frappe-ui'

const route = useRoute()

const navItemDefs = [
	{ label: 'Home', icon: 'home', to: '/' },
	{ label: 'My Day', icon: 'calendar', to: '/my-day' },
	{ label: 'My Tasks', icon: 'check-square', to: '/my-tasks' },
	{ label: 'Clients', icon: 'users', to: '/clients' },
	{ label: 'Owner Queue', icon: 'check-circle', to: '/owner-queue' },
	{ label: 'Pipeline', icon: 'trending-up', to: '/pipeline' },
	{ label: 'Standup', icon: 'activity', to: '/standup' },
]

const navItems = computed(() =>
	navItemDefs.map((item) => ({ ...item, isActive: route.path === item.to }))
)
</script>
