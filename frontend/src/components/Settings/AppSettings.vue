<template>
	<SettingsDialog v-model:open="settingsState.open" v-model:tab="settingsState.tab" size="5xl">
		<SettingsSidebar>
			<SettingsNavGroup v-for="group in groups" :key="group" :label="group">
				<SettingsNavItem v-for="section in sections.filter((item) => item.group === group)" :key="section.key" :value="section.key">
					<template #prefix>
						<Avatar v-if="section.key === 'profile'" :image="session.user_image || undefined" :label="session.full_name" size="xs" />
						<Icon v-else :icon="section.icon" class="size-4 shrink-0 text-ink-gray-6" />
					</template>
					{{ section.label }}
				</SettingsNavItem>
			</SettingsNavGroup>
		</SettingsSidebar>

		<SettingsContent>
			<SettingsPanel v-for="section in sections" :key="section.key" :value="section.key">
				<!-- Each section draws its own heading and padding, so the panel only scrolls it. -->
				<div class="min-h-0 flex-1 overflow-y-auto">
					<component :is="section.component" v-if="section.group !== 'Workspace'" />
					<AsyncState v-else :status="workspace.status" :error="workspace.error" @retry="workspace.reload">
						<component :is="section.component" :settings="workspace.data" @saved="onSaved" />
					</AsyncState>
				</div>
			</SettingsPanel>
		</SettingsContent>
	</SettingsDialog>
</template>

<script setup>
import { computed, markRaw } from 'vue'
import { Avatar, Icon, SettingsContent, SettingsDialog, SettingsNavGroup, SettingsNavItem, SettingsPanel, SettingsSidebar } from 'frappe-ui'
import ContributionSettings from '@/components/Settings/ContributionSettings.vue'
import GitHubSettings from '@/components/Settings/GitHubSettings.vue'
import GoogleMeetSettings from '@/components/Settings/GoogleMeetSettings.vue'
import MilestonesSettings from '@/components/Settings/MilestonesSettings.vue'
import ModulesSettings from '@/components/Settings/ModulesSettings.vue'
import NotificationSettings from '@/components/Settings/NotificationSettings.vue'
import ProfileSettings from '@/components/Settings/ProfileSettings.vue'
import TaskSizesSettings from '@/components/Settings/TaskSizesSettings.vue'
import TaskTypesSettings from '@/components/Settings/TaskTypesSettings.vue'
import TeamsSettings from '@/components/Settings/TeamsSettings.vue'
import TimesheetSettings from '@/components/Settings/TimesheetSettings.vue'
import WorkNatureSettings from '@/components/Settings/WorkNatureSettings.vue'
import WorkingHoursSettings from '@/components/Settings/WorkingHoursSettings.vue'
import AsyncState from '@/components/ui/AsyncState.vue'
import { useQuery } from '@/composables/useQuery'
import { settingsState } from '@/composables/useSettings'
import { reloadMeta } from '@/stores/meta'
import { session } from '@/stores/session'

const GROUPS = ['You', 'Workspace', 'Connections']
const SECTIONS = [
	{ key: 'profile', label: 'Profile', group: 'You', component: markRaw(ProfileSettings) },
	{ key: 'notifications', label: 'Notifications', icon: 'lucide-bell', group: 'You', component: markRaw(NotificationSettings) },
	{ key: 'teams', label: 'Teams', icon: 'lucide-users-round', group: 'Workspace', component: markRaw(TeamsSettings) },
	{ key: 'milestones', label: 'Streaks and perks', icon: 'lucide-trophy', group: 'Workspace', component: markRaw(MilestonesSettings) },
	{ key: 'sizes', label: 'Task sizes', icon: 'lucide-ruler', group: 'Workspace', component: markRaw(TaskSizesSettings) },
	{ key: 'types', label: 'Task types', icon: 'lucide-tag', group: 'Workspace', component: markRaw(TaskTypesSettings) },
	{ key: 'natures', label: 'Nature of work', icon: 'lucide-wrench', group: 'Workspace', component: markRaw(WorkNatureSettings) },
	{ key: 'modules', label: 'Modules', icon: 'lucide-layers', group: 'Workspace', component: markRaw(ModulesSettings) },
	{ key: 'hours', label: 'Working hours', icon: 'lucide-clock', group: 'Workspace', component: markRaw(WorkingHoursSettings) },
	{ key: 'timesheets', label: 'Timesheets', icon: 'lucide-timer', group: 'Workspace', component: markRaw(TimesheetSettings) },
	{ key: 'contribution', label: 'Contribution', icon: 'lucide-chart-pie', group: 'Workspace', component: markRaw(ContributionSettings) },
	// Loads its own data; only a System Manager connects outside services.
	{ key: 'google', label: 'Google Meet', icon: 'lucide-video', group: 'Connections', component: markRaw(GoogleMeetSettings) },
	{ key: 'github', label: 'GitHub', icon: 'lucide-git-branch', group: 'Connections', component: markRaw(GitHubSettings), systemManager: true },
]
const sections = computed(() => SECTIONS.filter((section) => !section.systemManager || session.is_system_manager))
const groups = computed(() => GROUPS.filter((group) => sections.value.some((section) => section.group === group)))

const isWorkspaceTab = computed(() => SECTIONS.find((section) => section.key === settingsState.tab)?.group === 'Workspace')

const workspace = useQuery('ob_projects.api.settings.get_workspace_settings', () => ({}), {
	enabled: () => settingsState.open && isWorkspaceTab.value,
})

function onSaved(data) {
	workspace.setData(data)
	reloadMeta()
}
</script>
