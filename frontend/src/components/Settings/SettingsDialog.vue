<template>
	<Dialog v-model="open" :options="{ size: '3xl' }">
		<template #body>
			<div class="flex h-[32rem]">
				<div class="w-48 shrink-0 border-r border-outline-gray-2 p-2">
					<SidebarItem
						v-for="tab in tabs"
						:key="tab.label"
						:label="tab.label"
						:isActive="activeTab === tab.label"
						:onClick="() => (activeTab = tab.label)"
					/>
				</div>
				<div class="flex-1 overflow-auto">
					<component :is="activeTabComponent" />
				</div>
			</div>
		</template>
	</Dialog>
</template>

<script setup>
// Minimal Settings dialog shell: a single "Profile" tab, read-only. This is
// deliberately not a full port of CRM's multi-tab Settings.vue — this app has
// nothing else to configure yet. The Dialog + SidebarItem-nav +
// dynamic-tab-content shape is kept so more tabs can be added later without
// restructuring this component.
import { ref, computed, markRaw } from 'vue'
import { Dialog, SidebarItem } from 'frappe-ui'
import ProfileSettings from './ProfileSettings.vue'
import NotificationSettings from './NotificationSettings.vue'

const open = defineModel('open', { type: Boolean, default: false })

const tabs = [
	{ label: 'Profile', component: markRaw(ProfileSettings) },
	{ label: 'Notifications', component: markRaw(NotificationSettings) },
]
const activeTab = ref(tabs[0].label)
const activeTabComponent = computed(
	() => tabs.find((t) => t.label === activeTab.value)?.component,
)
</script>
