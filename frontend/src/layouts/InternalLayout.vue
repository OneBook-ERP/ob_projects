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
						<Icon :icon="item.icon" class="size-4 text-ink-gray-6" />
					</template>
				</SidebarItem>
			</template>
			<template #footer-items>
				<Avatar
					label="U"
					size="md"
					class="mx-2 cursor-pointer"
					@click="settingsOpen = true"
				/>
			</template>
		</Sidebar>
		<main class="flex-1 overflow-auto">
			<router-view />
		</main>
		<SettingsDialog v-model:open="settingsOpen" />
	</div>
</template>

<script setup>
import { computed, ref } from 'vue'
import { useRoute } from 'vue-router'
import { Sidebar, SidebarItem, Avatar } from 'frappe-ui'
import Icon from '@/components/Icon.vue'
import SettingsDialog from '../components/Settings/SettingsDialog.vue'

const route = useRoute()
const settingsOpen = ref(false)

// Icon ids are lucide sprite ids (see frontend/src/components/Icon.vue), not
// feather names: lucide renamed some icons on its fork of feather, e.g.
// 'home' -> 'house' and 'check-square'/'check-circle' -> 'square-check'/
// 'circle-check'. Verified against node_modules/lucide-static/sprite.svg.
const navItemDefs = [
	{ label: 'Home', icon: 'house', to: '/' },
	{ label: 'My Day', icon: 'calendar', to: '/my-day' },
	{ label: 'My Tasks', icon: 'square-check', to: '/my-tasks' },
	{ label: 'Clients', icon: 'users', to: '/clients' },
	{ label: 'Owner Queue', icon: 'circle-check', to: '/owner-queue' },
	{ label: 'Pipeline', icon: 'trending-up', to: '/pipeline' },
	{ label: 'Standup', icon: 'activity', to: '/standup' },
]

const navItems = computed(() =>
	navItemDefs.map((item) => ({ ...item, isActive: route.path === item.to }))
)
</script>
