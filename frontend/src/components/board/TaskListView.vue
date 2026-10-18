<template>
	<div class="overflow-x-auto px-4 py-3 sm:px-6">
		<table class="w-full min-w-[900px] border-separate border-spacing-0 text-base text-ink-gray-8">
			<thead>
				<tr>
					<th
						v-for="column in visibleColumns"
						:key="column.key"
						scope="col"
						:class="['sticky top-0 border-b border-outline-gray-2 bg-surface-base px-3 py-2 text-left text-sm font-medium text-ink-gray-5', column.class]"
						:aria-sort="sort.key === column.key ? (sort.asc ? 'ascending' : 'descending') : 'none'"
					>
						<button type="button" class="inline-flex items-center gap-1 hover:text-ink-gray-8" @click="toggleSort(column.key)">
							{{ column.label }}
							<span v-if="sort.key === column.key" aria-hidden="true">{{ sort.asc ? '↑' : '↓' }}</span>
						</button>
					</th>
				</tr>
			</thead>
			<tbody>
				<tr
					v-for="task in sortedTasks"
					:key="task.name"
					tabindex="0"
					class="cursor-pointer hover:bg-surface-gray-1 focus-visible:bg-surface-gray-2 focus-visible:outline-none"
					@click="openTask(task.name)"
					@keydown.enter="openTask(task.name)"
				>
					<td class="border-b border-outline-gray-1 px-3 py-2">
						<div class="font-medium text-ink-gray-9">{{ task.subject }}</div>
						<div class="font-mono text-xs text-ink-gray-4">{{ task.name }}</div>
					</td>
					<td class="border-b border-outline-gray-1 px-3 py-2"><StatusDot :status="task.cycle_status" :for-client="forClient" /></td>
					<td v-if="showProject" class="border-b border-outline-gray-1 px-3 py-2 text-ink-gray-7">{{ task.project_name || '—' }}</td>
					<td class="border-b border-outline-gray-1 px-3 py-2">
						<span v-if="task.assignees?.length" class="flex items-center gap-2 text-ink-gray-7">
							<AvatarStack :people="task.assignees" size="sm" />
							<span class="truncate">{{ task.assignees[0].full_name }}<template v-if="task.assignees.length > 1"> +{{ task.assignees.length - 1 }}</template></span>
						</span>
						<span v-else class="text-ink-gray-4">Unassigned</span>
					</td>
					<td v-if="!forClient" class="border-b border-outline-gray-1 px-3 py-2">
						<Chip v-if="task.priority" :tone="priorityMeta(task.priority).tone" :label="task.priority" />
					</td>
					<td class="border-b border-outline-gray-1 px-3 py-2 text-ink-gray-7">{{ task.task_size || '—' }}</td>
					<td class="border-b border-outline-gray-1 px-3 py-2">
						<Chip v-if="dueOf(task)" :tone="dueOf(task).tone" :label="dueOf(task).label" />
						<span v-else class="text-ink-gray-4">—</span>
					</td>
					<td class="border-b border-outline-gray-1 px-3 py-2 tabular-nums text-ink-gray-6">
						{{ task.checklist_total ? `${task.checklist_done}/${task.checklist_total}` : '—' }}
					</td>
					<td v-if="!forClient" class="border-b border-outline-gray-1 px-3 py-2">
						<Chip v-if="task.bounce_count" tone="red" icon="lucide-rotate-ccw" :label="task.bounce_count" />
					</td>
				</tr>
			</tbody>
		</table>
	</div>
</template>

<script setup>
import { computed, reactive } from 'vue'
import Chip from '@/components/ui/Chip.vue'
import StatusDot from '@/components/ui/StatusDot.vue'
import AvatarStack from '@/components/ui/AvatarStack.vue'
import { useTaskDrawer } from '@/composables/useTaskDrawer'
import { dueInfo } from '@/design/dates'
import { priorityMeta } from '@/design/priority'
import { STATUS_GROUPS, isDone } from '@/design/status'

const props = defineProps({
	tasks: { type: Array, required: true },
	showProject: { type: Boolean, default: false },
	forClient: { type: Boolean, default: false },
})

const { openTask } = useTaskDrawer()
const sort = reactive({ key: 'exp_end_date', asc: true })

const COLUMNS = [
	{ key: 'subject', label: 'Task', class: 'w-[34%]' },
	{ key: 'cycle_status', label: 'Status' },
	{ key: 'project_name', label: 'Project', internalOrProject: true },
	{ key: 'assignee', label: 'Assignees' },
	{ key: 'priority', label: 'Priority', internal: true },
	{ key: 'size', label: 'Size' },
	{ key: 'exp_end_date', label: 'Due' },
	{ key: 'checklist', label: 'Checklist' },
	{ key: 'bounce_count', label: 'Sent back', internal: true },
]

const visibleColumns = computed(() =>
	COLUMNS.filter((column) => (!column.internalOrProject || props.showProject) && (!column.internal || !props.forClient)),
)

const STATUS_ORDER = STATUS_GROUPS.flatMap((group) => group.statuses)

function sortValue(task, key) {
	if (key === 'cycle_status') return STATUS_ORDER.indexOf(task.cycle_status)
	if (key === 'assignee') return task.assignees?.[0]?.full_name || '￿'
	if (key === 'priority') return priorityMeta(task.priority).rank
	if (key === 'size') return task.size_minutes ?? 99999
	if (key === 'checklist') return task.checklist_total ? task.checklist_done / task.checklist_total : -1
	if (key === 'exp_end_date') return task.exp_end_date || '￿'
	return task[key] ?? ''
}

const sortedTasks = computed(() =>
	[...props.tasks].sort((a, b) => {
		const left = sortValue(a, sort.key)
		const right = sortValue(b, sort.key)
		const order = typeof left === 'number' ? left - right : String(left).localeCompare(String(right))
		return sort.asc ? order : -order
	}),
)

function toggleSort(key) {
	sort.asc = sort.key === key ? !sort.asc : true
	sort.key = key
}

function dueOf(task) {
	return dueInfo(task.exp_end_date, { done: isDone(task.cycle_status) })
}
</script>
