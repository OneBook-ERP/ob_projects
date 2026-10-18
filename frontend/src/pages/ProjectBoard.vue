<template>
	<div class="flex h-full min-h-0 flex-col">
		<PageHeader :title="project?.project_name || route.params.project" :subtitle="subtitle">
			<template #controls>
				<Chip v-if="project" :tone="project.engagement === 'Internal' ? 'gray' : 'blue'" :label="project.engagement === 'Internal' ? 'Internal' : 'Client project'" />
				<Chip v-if="project?.delivery_stage" :tone="STAGE_TONES[project.delivery_stage]" :label="project.delivery_stage" />
				<BoardControls :prefs="prefs" />
			</template>
			<template #actions>
				<Button v-if="project?.customer" icon-left="lucide-building-2" label="Client" :route="{ path: '/clients', query: { customer: project.customer } }" />
				<Button variant="solid" icon-left="lucide-plus" label="New task" @click="openCreateTask({ project: projectName })" />
			</template>
			<template #toolbar>
				<FilterBar :filters="prefs.filters" :fields="['assignee']" :pin-route="`/projects/${encodeURIComponent(projectName)}`" :pin-state="currentState" />
			</template>
		</PageHeader>

		<AsyncState :status="board.status" :error="board.error" :empty="!tasks.length" @retry="board.reload">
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
	</div>
</template>

<script setup>
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { Button } from 'frappe-ui'
import BoardControls from '@/components/board/BoardControls.vue'
import FilterBar from '@/components/board/FilterBar.vue'
import KanbanBoard from '@/components/board/KanbanBoard.vue'
import TaskListView from '@/components/board/TaskListView.vue'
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
import { STAGE_TONES } from '@/design/projectStatus'
import { isDone } from '@/design/status'
import { useMeta } from '@/stores/meta'

const route = useRoute()
const meta = useMeta()
// One set of board preferences for every project, like the client boards share theirs.
const prefs = useViewPrefs('project-board', { view: 'board', groupBy: 'status', filters: EMPTY_FILTERS })
const { currentState } = useSavedView(prefs)

const projectName = computed(() => route.params.project)
const project = computed(() => meta.projects.find((row) => row.name === projectName.value))

// Internal work is started and finished (SHORT_FLOW): it is never reviewed or sent to a client.
const skipGroups = computed(() => (project.value?.engagement === 'Internal' ? ['In Review', 'Client'] : []))

const board = useTaskBoard('ob_projects.api.boards.get_project_board', () => ({ project: projectName.value, filters: prefs.filters }))

const tasks = computed(() => board.data || [])
const hasFilters = computed(() => Object.values(prefs.filters).some(Boolean))
const subtitle = computed(() => {
	if (!board.loaded) return ''
	const open = tasks.value.filter((task) => !isDone(task.cycle_status)).length
	const client = meta.customers.find((row) => row.name === project.value?.customer)?.customer_name
	return [client, `${open} open tasks`].filter(Boolean).join(' · ')
})
</script>
