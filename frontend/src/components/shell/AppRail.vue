<template>
	<SidebarRail>
		<!-- The logo switches apps, as in Frappe's own apps; the sections below move within this one. -->
		<Dropdown :options="[{ group: 'Switch to', options: appMenuOptions() }]" side="right" align="start" :offset="8">
			<span class="flex">
				<SidebarRailItem label="OB Projects" description="Switch app">
					<img :src="logoUrl" alt="" class="size-7 rounded-4" />
				</SidebarRailItem>
			</span>
		</Dropdown>

		<div class="flex w-full flex-1 flex-col items-center gap-3 pt-3">
			<SidebarRailItem
				v-for="section in sections"
				:key="section.key"
				:label="section.label"
				:icon="section.icon"
				:route="section.route"
				:active="route.meta.section === section.key"
			/>
		</div>

		<div class="flex flex-col items-center gap-2.5 pb-1">
			<SidebarRailItem label="New task" description="Press C" variant="ghost" icon="lucide-plus" @click="$emit('create')" />
			<SidebarRailItem label="Search" description="⌘K" variant="ghost" icon="lucide-search" @click="openPalette" />
			<SidebarRailItem label="Notifications" variant="ghost" icon="lucide-bell" :badge="inbox.unread" badge-style="dot" @click="$emit('notifications')" />
			<SidebarRailItem
				:label="shell.sidebarHidden ? 'Show sidebar' : 'Hide sidebar'"
				variant="ghost"
				:icon="shell.sidebarHidden ? 'lucide-panel-left-open' : 'lucide-panel-left-close'"
				@click="toggleSidebar"
			/>
			<UserMenu rail />
		</div>
	</SidebarRail>
</template>

<script setup>
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { Dropdown, SidebarRail, SidebarRailItem } from 'frappe-ui'
import logoUrl from '@/assets/logo.svg'
import UserMenu from '@/components/shell/UserMenu.vue'
import { openPalette } from '@/composables/usePalette'
import { shell, toggleSidebar } from '@/composables/useShell'
import { SECTIONS } from '@/design/navigation'
import { appMenuOptions, useApps } from '@/stores/apps'
import { useInbox } from '@/stores/notifications'
import { session } from '@/stores/session'

defineEmits(['create', 'notifications'])

useApps()
const route = useRoute()
const inbox = useInbox()

const sections = computed(() => SECTIONS.filter((section) => !section.managerOnly || session.is_system_manager))
</script>
