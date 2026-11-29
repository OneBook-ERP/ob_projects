<template>
	<div class="flex h-full min-h-0 flex-col">
		<PageHeader :title="pageTitle" :subtitle="subtitle">
			<template #controls>
				<!-- Managers open anyone's tasks here: the same board, for that person. -->
				<div v-if="session.can_manage" class="w-48">
					<Picker :model-value="person" :options="personOptions" placeholder="Me" aria-label="Whose tasks" @update:model-value="setPerson" />
				</div>
				<TeamScopeChip />
				<BoardControls :prefs="prefs" />
				<Button
					v-if="reviews.data && isMe"
					route="/owner-queue"
					variant="subtle"
					icon-left="lucide-circle-check"
					:label="`${reviews.data} ${reviews.data === 1 ? 'review' : 'reviews'} waiting`"
					title="Review tasks are worked from the Review queue, not listed here"
				/>
			</template>
			<template #actions>
				<Button variant="solid" icon-left="lucide-plus" label="New task" @click="openCreateTask({ assignee: person })" />
			</template>
			<template #toolbar>
				<FilterBar :filters="prefs.filters" :fields="['project']" pin-route="/my-tasks" :pin-state="currentState" />
			</template>
		</PageHeader>

		<AsyncState :status="board.status" :error="board.error" :empty="!tasks.length && hasFilters" @retry="board.reload">
			<template #loading>
				<SkeletonBoard />
			</template>
			<template #empty>
				<EmptyState icon="lucide-square-check" title="No tasks match these filters" message="Try widening the search or clearing a filter.">
					<Button label="Clear filters" @click="Object.assign(prefs.filters, EMPTY_FILTERS)" />
				</EmptyState>
			</template>
			<KanbanBoard
				v-if="prefs.view === 'board'"
				:tasks="tasks"
				:group-by="prefs.groupBy"
				editable
				show-project
				:quick-add-defaults="{ assignee: person }"
				@patch="board.patchTask"
				@refresh="board.reload"
			/>
			<div v-else class="min-h-0 flex-1 overflow-auto">
				<EmptyState v-if="!tasks.length" icon="lucide-square-check" title="Nothing assigned to you" message="Tasks assigned to you show up here." />
				<TaskListView v-else :tasks="tasks" show-project />
			</div>
		</AsyncState>
	</div>
</template>

<script setup>
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Button } from 'frappe-ui'
import BoardControls from '@/components/board/BoardControls.vue'
import FilterBar from '@/components/board/FilterBar.vue'
import KanbanBoard from '@/components/board/KanbanBoard.vue'
import TaskListView from '@/components/board/TaskListView.vue'
import { EMPTY_FILTERS } from '@/components/board/filters'
import AsyncState from '@/components/ui/AsyncState.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import Picker from '@/components/ui/Picker.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import SkeletonBoard from '@/components/ui/SkeletonBoard.vue'
import { openCreateTask } from '@/composables/useCreate'
import { useSavedView } from '@/composables/useSavedView'
import { useTaskBoard } from '@/composables/useTaskBoard'
import { useQuery } from '@/composables/useQuery'
import { useViewPrefs } from '@/composables/useViewPrefs'
import { onChange } from '@/realtime'
import { dayDiff } from '@/design/dates'
import { isDone } from '@/design/status'
import { meta, useMeta, userOptions } from '@/stores/meta'
import { session } from '@/stores/session'
import TeamScopeChip from '@/components/shell/TeamScopeChip.vue'
import { useTeams } from '@/stores/teams'

useMeta()
const teams = useTeams()
const prefs = useViewPrefs('my-tasks', { view: 'board', groupBy: 'status', filters: EMPTY_FILTERS })
// Whose tasks: the URL says, so a manager can link to someone's board.
const route = useRoute()
const router = useRouter()
const person = computed(() => (session.can_manage && route.query.person) || session.user)
const isMe = computed(() => person.value === session.user)
const personName = computed(() => meta.users.find((row) => row.user === person.value)?.full_name || person.value)
const pageTitle = computed(() => (isMe.value ? 'My Tasks' : `${personName.value}'s tasks`))
const personOptions = computed(() => userOptions().map((option) => (option.value === session.user ? { ...option, label: `${option.label} (me)` } : option)))

function setPerson(user) {
	router.replace({ query: { ...route.query, person: user && user !== session.user ? user : undefined } })
}

const board = useTaskBoard('ob_projects.api.boards.get_resource_board', () => ({
	user: person.value,
	filters: prefs.filters,
	team: teams.current,
}))
// A pin made while looking at someone's tasks opens on that person again.
const { currentState } = useSavedView(prefs, { query: () => (isMe.value ? {} : { person: person.value }) })
const reviews = useQuery('ob_projects.api.boards.get_open_reviews')
onChange('task', reviews.reload)

const tasks = computed(() => board.data || [])
const hasFilters = computed(() => Object.values(prefs.filters).some(Boolean))

const subtitle = computed(() => {
	if (!board.loaded) return ''
	const open = tasks.value.filter((task) => !isDone(task.cycle_status))
	const late = open.filter((task) => dayDiff(task.exp_end_date) < 0).length
	return `${open.length} open${late ? ` · ${late} overdue` : ''}`
})
</script>
