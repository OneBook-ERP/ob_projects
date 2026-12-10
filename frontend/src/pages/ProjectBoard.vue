<template>
	<div class="flex h-full min-h-0 flex-col">
		<PageHeader :title="project?.project_name || route.params.project" :subtitle="subtitle">
			<template #controls>
				<Chip v-if="project" :tone="project.engagement === 'Internal' ? 'gray' : 'blue'" :label="project.engagement === 'Internal' ? 'Internal' : 'Client project'" />
				<Chip v-if="project?.delivery_stage" :tone="STAGE_TONES[project.delivery_stage]" :label="project.delivery_stage" />
				<BoardControls v-if="tab === 'board'" :prefs="prefs" />
			</template>
			<template #actions>
				<Dropdown v-if="session.is_system_manager" :options="deskOptions">
					<Button icon-left="lucide-external-link" label="Desk" />
				</Dropdown>
				<Dropdown :options="sheetOptions">
					<Button icon-left="lucide-sheet" label="Excel" />
				</Dropdown>
				<Button v-if="project?.customer" icon-left="lucide-building-2" label="Client" :route="{ path: '/clients', query: { customer: project.customer } }" />
				<Button variant="solid" icon-left="lucide-plus" label="New task" @click="openCreateTask({ project: projectName })" />
			</template>
			<template #toolbar>
				<div class="flex flex-wrap items-center gap-3">
					<TabButtons v-model="tab" :options="TABS" />
					<FilterBar v-if="tab === 'board'" :filters="prefs.filters" :fields="['assignee']" :pin-route="`/projects/${encodeURIComponent(projectName)}`" :pin-state="currentState" />
				</div>
			</template>
		</PageHeader>

		<ProjectOverview v-if="tab === 'overview'" :project="projectName" :tasks="tasks" />
		<ProjectDocs v-else-if="tab === 'docs'" :project="projectName" />
		<ProjectKnowledge v-else-if="tab === 'knowledge'" :project="projectName" />
		<ProjectCode v-else-if="tab === 'code'" :project="projectName" />
		<AsyncState v-else :status="board.status" :error="board.error" :empty="!tasks.length" @retry="board.reload">
			<template #loading>
				<SkeletonBoard />
			</template>
			<template #empty>
				<EmptyState v-if="hasFilters" icon="lucide-square-check" title="No tasks match these filters" message="Try widening the search or clearing a filter.">
					<Button label="Clear filters" @click="Object.assign(prefs.filters, EMPTY_FILTERS)" />
				</EmptyState>
				<KanbanBoard v-else :tasks="[]" editable :quick-add-defaults="{ project: projectName }" :skip-groups="skipGroups" @refresh="board.reload" />
			</template>
			<KanbanBoard
				v-if="prefs.view === 'board'"
				:tasks="tasks"
				:group-by="prefs.groupBy"
				editable
				:quick-add-defaults="{ project: projectName }"
				:skip-groups="skipGroups"
				@patch="board.patchTask"
				@refresh="board.reload"
			/>
			<div v-else class="min-h-0 flex-1 overflow-auto">
				<TaskListView :tasks="tasks" />
			</div>
		</AsyncState>
		<ImportTasksDialog v-model:open="importOpen" :project="projectName" @imported="board.reload" />
	</div>
</template>

<script setup>
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Button, Dropdown, TabButtons } from 'frappe-ui'
import BoardControls from '@/components/board/BoardControls.vue'
import FilterBar from '@/components/board/FilterBar.vue'
import KanbanBoard from '@/components/board/KanbanBoard.vue'
import TaskListView from '@/components/board/TaskListView.vue'
import ImportTasksDialog from '@/components/project/ImportTasksDialog.vue'
import ProjectCode from '@/components/project/ProjectCode.vue'
import ProjectDocs from '@/components/project/ProjectDocs.vue'
import ProjectKnowledge from '@/components/project/ProjectKnowledge.vue'
import ProjectOverview from '@/components/project/ProjectOverview.vue'
import { EMPTY_FILTERS } from '@/components/board/filters'
import AsyncState from '@/components/ui/AsyncState.vue'
import Chip from '@/components/ui/Chip.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import SkeletonBoard from '@/components/ui/SkeletonBoard.vue'
import { openCreateTask } from '@/composables/useCreate'
import { useSavedView } from '@/composables/useSavedView'
import { useTaskBoard } from '@/composables/useTaskBoard'
import { useViewPrefs } from '@/composables/useViewPrefs'
import { openInDesk } from '@/design/desk'
import { STAGE_TONES } from '@/design/projectStatus'
import { downloadTemplate, exportTasks } from '@/design/taskSheet'
import { isDone } from '@/design/status'
import { useMeta } from '@/stores/meta'
import { session } from '@/stores/session'

const TABS = [
	{ label: 'Overview', value: 'overview' },
	{ label: 'Board', value: 'board' },
	{ label: 'Docs', value: 'docs' },
	{ label: 'Knowledge', value: 'knowledge' },
	{ label: 'Code', value: 'code' },
]

const route = useRoute()
const router = useRouter()
// In the URL, so a link can open the board straight away.
const tab = computed({
	get: () => (TABS.some((option) => option.value === route.query.tab) ? route.query.tab : 'overview'),
	set: (value) => router.replace({ query: { ...route.query, tab: value === 'overview' ? undefined : value } }),
})
const meta = useMeta()
// One set of board preferences for every project, like the client boards share theirs.
const prefs = useViewPrefs('project-board', { view: 'board', groupBy: 'status', filters: EMPTY_FILTERS })
// A pin is made from the Board tab, so it opens there.
const { currentState } = useSavedView(prefs, { query: () => ({ tab: 'board' }) })

const projectName = computed(() => route.params.project)
const deskOptions = computed(() => [
	{ label: 'Project', icon: 'lucide-folder', onClick: () => openInDesk('Project', projectName.value) },
	{ label: 'Tasks', icon: 'lucide-square-check', onClick: () => openInDesk('Task', null, { project: projectName.value }) },
	// Timesheet rows carry the project, so Desk filters the sheets by it.
	{ label: 'Timesheets', icon: 'lucide-clock', onClick: () => openInDesk('Timesheet', null, { project: projectName.value }) },
])
const project = computed(() => meta.projects.find((row) => row.name === projectName.value))

// Internal work is started and finished (SHORT_FLOW): it is never reviewed or sent to a client.
const skipGroups = computed(() => (project.value?.engagement === 'Internal' ? ['In Review', 'Client'] : []))

const board = useTaskBoard('ob_projects.api.boards.get_project_board', () => ({ project: projectName.value, filters: prefs.filters }))

const tasks = computed(() => board.data || [])

const importOpen = ref(false)
const sheetOptions = computed(() => [
	{ label: 'Export these tasks', icon: 'lucide-file-down', onClick: () => exportTasks(projectName.value, prefs.filters) },
	{ label: 'Download a template', icon: 'lucide-file-spreadsheet', onClick: () => downloadTemplate(projectName.value) },
	{ label: 'Import from Excel', icon: 'lucide-file-up', onClick: () => (importOpen.value = true) },
])
const hasFilters = computed(() => Object.values(prefs.filters).some(Boolean))
const subtitle = computed(() => {
	if (!board.loaded) return ''
	const open = tasks.value.filter((task) => !isDone(task.cycle_status)).length
	const client = meta.customers.find((row) => row.name === project.value?.customer)?.customer_name
	return [client, `${open} open tasks`].filter(Boolean).join(' · ')
})
</script>
