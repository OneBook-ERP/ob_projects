<template>
	<div class="flex h-full min-h-0 flex-col">
		<PageHeader title="Settings" :subtitle="current.group === 'Workspace' && workspace.data && !workspace.data.can_manage ? 'Workspace settings are managed by Projects Managers' : ''" />

		<div class="flex min-h-0 flex-1 flex-col md:flex-row">
			<nav class="flex shrink-0 gap-1 overflow-x-auto border-b border-outline-gray-2 p-2 md:w-56 2xl:w-64 md:flex-col md:border-b-0 md:border-r" aria-label="Settings sections">
				<template v-for="group in GROUPS" :key="group">
					<p class="hidden px-2 pb-1 pt-3 text-xs font-medium text-ink-gray-5 md:block">{{ group }}</p>
					<router-link
						v-for="section in SECTIONS.filter((item) => item.group === group)"
						:key="section.key"
						:to="{ query: { section: section.key } }"
						replace
						:aria-current="current.key === section.key ? 'page' : undefined"
						:class="[
							'flex shrink-0 items-center gap-2 rounded-md px-2 py-1.5 text-sm transition-colors',
							current.key === section.key ? 'bg-surface-gray-3 font-medium text-ink-gray-9' : 'text-ink-gray-6 hover:bg-surface-gray-2',
						]"
					>
						<Icon :icon="section.icon" class="size-4" />
						{{ section.label }}
					</router-link>
				</template>
			</nav>

			<div class="min-h-0 flex-1 overflow-y-auto">
				<div class="max-w-3xl 2xl:max-w-5xl">
					<component :is="current.component" v-if="current.group === 'You'" />
					<AsyncState v-else :status="workspace.status" :error="workspace.error" @retry="workspace.reload">
						<component :is="current.component" :settings="workspace.data" @saved="onSaved" />
					</AsyncState>
				</div>
			</div>
		</div>
	</div>
</template>

<script setup>
import { computed, markRaw } from 'vue'
import { useRoute } from 'vue-router'
import Icon from '@/components/Icon.vue'
import ModulesSettings from '@/components/Settings/ModulesSettings.vue'
import NotificationSettings from '@/components/Settings/NotificationSettings.vue'
import ProfileSettings from '@/components/Settings/ProfileSettings.vue'
import TaskSizesSettings from '@/components/Settings/TaskSizesSettings.vue'
import MilestonesSettings from '@/components/Settings/MilestonesSettings.vue'
import TeamsSettings from '@/components/Settings/TeamsSettings.vue'
import TaskTypesSettings from '@/components/Settings/TaskTypesSettings.vue'
import TimesheetSettings from '@/components/Settings/TimesheetSettings.vue'
import WorkingHoursSettings from '@/components/Settings/WorkingHoursSettings.vue'
import AsyncState from '@/components/ui/AsyncState.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import { useQuery } from '@/composables/useQuery'
import { reloadMeta } from '@/stores/meta'

const GROUPS = ['You', 'Workspace']
const SECTIONS = [
	{ key: 'profile', label: 'Profile', icon: 'user', group: 'You', component: markRaw(ProfileSettings) },
	{ key: 'notifications', label: 'Notifications', icon: 'bell', group: 'You', component: markRaw(NotificationSettings) },
	{ key: 'teams', label: 'Teams', icon: 'users-round', group: 'Workspace', component: markRaw(TeamsSettings) },
	{ key: 'milestones', label: 'Streaks and perks', icon: 'trophy', group: 'Workspace', component: markRaw(MilestonesSettings) },
	{ key: 'sizes', label: 'Task sizes', icon: 'timer', group: 'Workspace', component: markRaw(TaskSizesSettings) },
	{ key: 'types', label: 'Task types', icon: 'tag', group: 'Workspace', component: markRaw(TaskTypesSettings) },
	{ key: 'modules', label: 'Modules', icon: 'layers', group: 'Workspace', component: markRaw(ModulesSettings) },
	{ key: 'hours', label: 'Working hours', icon: 'clock', group: 'Workspace', component: markRaw(WorkingHoursSettings) },
	{ key: 'timesheets', label: 'Timesheets', icon: 'timer', group: 'Workspace', component: markRaw(TimesheetSettings) },
]

const route = useRoute()
const current = computed(() => SECTIONS.find((section) => section.key === route.query.section) || SECTIONS[0])

const workspace = useQuery('ob_projects.api.settings.get_workspace_settings', () => ({}), {
	enabled: () => current.value.group === 'Workspace',
})

function onSaved(data) {
	workspace.setData(data)
	reloadMeta()
}
</script>
