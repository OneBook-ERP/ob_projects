<template>
	<div class="flex h-full min-h-0 flex-col">
		<PageHeader title="Projects" :subtitle="subtitle">
			<template #controls>
				<TeamScopeChip />
				<TextInput v-model="search" type="search" placeholder="Search projects" class="w-56">
					<template #prefix><Icon icon="lucide-search" class="size-4 text-ink-gray-5" /></template>
				</TextInput>
			</template>
			<template #actions>
				<Button variant="solid" icon-left="lucide-plus" label="New project" @click="openCreateProject()" />
			</template>
			<template v-if="projects.length" #toolbar>
				<TabButtons v-model="prefs.status" :options="tabs" />
			</template>
		</PageHeader>

		<AsyncState :status="query.status" :error="query.error" :empty="!projects.length" @retry="query.reload">
			<template #loading>
				<SkeletonList />
			</template>
			<template #empty>
				<EmptyState icon="lucide-folder-kanban" title="No projects yet" message="A project holds a client's work from onboarding to go-live.">
					<Button variant="solid" label="Create a project" @click="openCreateProject()" />
				</EmptyState>
			</template>
			<div class="min-h-0 flex-1 overflow-auto px-4 py-3 sm:px-6">
				<table class="w-full min-w-[960px] border-separate border-spacing-0 text-base text-ink-gray-8">
					<thead>
						<tr>
							<th v-for="column in COLUMNS" :key="column" scope="col" class="sticky top-0 border-b border-outline-gray-2 bg-surface-base px-3 py-2 text-left text-sm-medium text-ink-gray-5">
								{{ column }}
							</th>
						</tr>
					</thead>
					<tbody>
						<tr
							v-for="project in visible"
							:key="project.name"
							tabindex="0"
							class="cursor-pointer hover:bg-surface-gray-1 focus-visible:bg-surface-gray-2 focus-visible:outline-none"
							@click="openProject(project)"
							@keydown.enter="openProject(project)"
						>
							<td class="border-b border-outline-gray-1 px-3 py-2">
								<div class="font-medium text-ink-gray-9">{{ project.project_name }}</div>
								<div class="text-sm text-ink-gray-5">{{ project.customer_name || 'Internal' }}</div>
							</td>
							<td class="border-b border-outline-gray-1 px-3 py-2">
								<Chip :tone="STAGE_TONES[project.delivery_stage]" :label="project.delivery_stage" />
							</td>
							<td class="border-b border-outline-gray-1 px-3 py-2">
								<Chip v-bind="PROJECT_HEALTH[project.health]" />
							</td>
							<td class="border-b border-outline-gray-1 px-3 py-2">
								<span class="flex items-center gap-2 text-sm tabular-nums text-ink-gray-6">
									<span class="h-1.5 w-24 overflow-hidden rounded-full bg-surface-gray-3">
										<span class="block h-full rounded-full bg-green-500" :style="{ width: `${donePct(project)}%` }" />
									</span>
									{{ project.task_done }}/{{ project.task_total }}
								</span>
							</td>
							<td class="border-b border-outline-gray-1 px-3 py-2 text-sm tabular-nums" :class="project.health === 'over_budget' ? 'text-ink-red-7' : 'text-ink-gray-6'">
								{{ hours(project) }}
							</td>
							<td class="border-b border-outline-gray-1 px-3 py-2 text-sm tabular-nums" :class="project.health === 'overdue' ? 'text-ink-red-7' : 'text-ink-gray-6'">
								{{ project.expected_end_date ? formatDate(project.expected_end_date) : '—' }}
							</td>
							<td class="border-b border-outline-gray-1 px-3 py-2">
								<span v-if="project.owner_info" class="flex items-center gap-2 text-sm text-ink-gray-7">
									<UserAvatar :person="project.owner_info" size="sm" />
									<span class="truncate">{{ project.owner_info.full_name }}</span>
								</span>
							</td>
						</tr>
					</tbody>
				</table>
				<p v-if="!visible.length" class="py-10 text-center text-sm text-ink-gray-5">No projects match.</p>
			</div>
		</AsyncState>
	</div>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { Button, Icon, TabButtons, TextInput } from 'frappe-ui'
import TeamScopeChip from '@/components/shell/TeamScopeChip.vue'
import AsyncState from '@/components/ui/AsyncState.vue'
import Chip from '@/components/ui/Chip.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import SkeletonList from '@/components/ui/SkeletonList.vue'
import UserAvatar from '@/components/ui/UserAvatar.vue'
import { openCreateProject } from '@/composables/useCreate'
import { useQuery } from '@/composables/useQuery'
import { useViewPrefs } from '@/composables/useViewPrefs'
import { formatDate } from '@/design/dates'
import { PROJECT_HEALTH, STAGE_TONES, statusTabs } from '@/design/projectStatus'
import { onChange } from '@/realtime'
import { useTeams } from '@/stores/teams'

const COLUMNS = ['Project', 'Stage', 'Status', 'Progress', 'Hours', 'Go-live', 'Owner']

const router = useRouter()
const teams = useTeams()
const prefs = useViewPrefs('projects', { status: 'all' })
const search = ref('')

const query = useQuery('ob_projects.api.projects.get_projects', () => ({ team: teams.current }))
onChange('project', () => query.reload())
onChange('task', () => query.reload())

const projects = computed(() => query.data || [])
const tabs = computed(() => statusTabs(projects.value, 'health', PROJECT_HEALTH))
// A remembered tab can empty out (the last overdue project ships); fall back to all.
watch(tabs, (options) => {
	if (query.loaded && !options.some((option) => option.value === prefs.status)) prefs.status = 'all'
})
const subtitle = computed(() => {
	if (!query.loaded) return ''
	const running = projects.value.filter((project) => project.health !== 'closed').length
	return `${running} running · ${projects.value.length - running} closed`
})

const visible = computed(() => {
	const needle = search.value.trim().toLowerCase()
	return projects.value.filter(
		(project) =>
			(prefs.status === 'all' || project.health === prefs.status) &&
			(!needle || `${project.project_name} ${project.customer_name || ''}`.toLowerCase().includes(needle)),
	)
})

function donePct(project) {
	return project.task_total ? (project.task_done / project.task_total) * 100 : 0
}

function hours(project) {
	const logged = `${Number(project.logged_hours || 0).toFixed(0)}h`
	return project.estimated_hours ? `${logged} of ${Number(project.estimated_hours).toFixed(0)}h` : logged
}

function openProject(project) {
	router.push(`/projects/${encodeURIComponent(project.name)}`)
}
</script>
