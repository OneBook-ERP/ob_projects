<template>
	<div class="flex h-full min-h-0 flex-col">
		<PageHeader title="Your project tasks" :subtitle="subtitle">
			<template #controls>
				<div class="w-full sm:w-56 2xl:w-72">
					<TextInput v-model="prefs.search" :debounce="300" placeholder="Search tasks" aria-label="Search tasks" />
				</div>
				<TabButtons v-model="prefs.view" :options="[{ label: 'Board', value: 'board' }, { label: 'List', value: 'list' }]" />
			</template>
			<template v-if="waitingCount" #actions>
				<Button variant="solid" :label="`Review ${waitingCount} waiting`" icon-right="lucide-arrow-right" route="/uat" />
			</template>
		</PageHeader>

		<AsyncState :status="board.status" :error="board.error" :empty="!tasks.length" @retry="board.reload">
			<template #loading>
				<SkeletonBoard />
			</template>
			<template #empty>
				<EmptyState
					icon="lucide-square-check"
					:title="prefs.search ? 'No tasks match your search' : 'No tasks yet'"
					:message="prefs.search ? 'Try a different word.' : 'Work the team plans for your projects will show up here.'"
				/>
			</template>
			<KanbanBoard v-if="prefs.view === 'board'" :tasks="tasks" for-client show-project @refresh="board.reload" />
			<div v-else class="min-h-0 flex-1 overflow-auto">
				<TaskListView :tasks="tasks" for-client show-project />
			</div>
		</AsyncState>
	</div>
</template>

<script setup>
import { computed } from 'vue'
import { Button, TabButtons, TextInput } from 'frappe-ui'
import KanbanBoard from '@/components/board/KanbanBoard.vue'
import TaskListView from '@/components/board/TaskListView.vue'
import AsyncState from '@/components/ui/AsyncState.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import SkeletonBoard from '@/components/ui/SkeletonBoard.vue'
import { useTaskBoard } from '@/composables/useTaskBoard'
import { useViewPrefs } from '@/composables/useViewPrefs'
import { isDone } from '@/design/status'
import { session } from '@/stores/session'

const prefs = useViewPrefs('client-tasks', { view: 'board', search: '' })
const board = useTaskBoard('ob_projects.api.boards.get_client_board', () => ({
	customer: session.customer,
	filters: { search: prefs.search },
}))

const tasks = computed(() => board.data || [])
const waitingCount = computed(() => tasks.value.filter((task) => ['UAT Queued', 'Client Review'].includes(task.cycle_status)).length)
const subtitle = computed(() => {
	if (!board.loaded) return ''
	const open = tasks.value.filter((task) => !isDone(task.cycle_status)).length
	return `${open} in progress · ${tasks.value.length - open} done`
})
</script>
