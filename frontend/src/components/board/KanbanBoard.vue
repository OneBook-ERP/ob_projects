<template>
	<div class="flex min-h-0 flex-1 flex-col">
		<div v-if="isNarrow && columns.length" class="overflow-x-auto px-4 pt-3">
			<TabButtons v-model="activeKey" :options="columns.map((c) => ({ label: `${c.label} · ${c.tasks.length}`, value: c.key }))" />
		</div>
		<div class="flex min-h-0 flex-1 gap-3 overflow-x-auto px-4 py-3 sm:px-6">
			<KanbanColumn
				v-for="column in visibleColumns"
				:key="column.key"
				:column="column"
				:class="isNarrow ? 'w-full' : 'w-72 xl:w-80 2xl:w-[22rem]'"
				:draggable="dragEnabled"
				:drop-state="dropStateFor(column.key)"
				:quick-add="quickAddFor(column)"
				:editable="editable"
				:show-project="showProject"
				:for-client="forClient"
				@drag-start="dragging = $event"
				@drag-end="onDragEnd"
			/>
		</div>
	</div>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { showToast } from '@/utils/toast'
import { TabButtons } from 'frappe-ui'
import KanbanColumn from './KanbanColumn.vue'
import { callForTask } from '@/api'
import { emitChange } from '@/realtime'
import { buildColumns } from '@/design/grouping'
import { STATUS_GROUPS } from '@/design/status'
import { blockedDragHint, legalDropColumns, resolveDragMove } from '@/utils/kanban'
import { useMediaQuery } from '@/composables/useMediaQuery'
import { isProjectOwner } from '@/stores/session'
import { track } from '@/utils/analytics'
import { startWork } from '@/utils/startWork'

const props = defineProps({
	tasks: { type: Array, required: true },
	groupBy: { type: String, default: 'status' },
	editable: { type: Boolean, default: false },
	showProject: { type: Boolean, default: false },
	forClient: { type: Boolean, default: false },
	// Field values every task added on this board starts with, e.g. { customer }.
	quickAddDefaults: { type: Object, default: () => ({}) },
	// Status columns this board's flow never reaches; still shown if a task is somehow there.
	skipGroups: { type: Array, default: () => [] },
})
const emit = defineEmits(['patch', 'refresh'])

const isNarrow = useMediaQuery('(max-width: 767px)')
const columns = computed(() =>
	buildColumns(props.tasks, props.groupBy).filter((column) => !props.skipGroups.includes(column.key) || column.tasks.length),
)
const activeKey = ref(null)
const dragging = ref(null)

watch(
	columns,
	(value) => {
		if (!value.some((column) => column.key === activeKey.value)) activeKey.value = value[0]?.key ?? null
	},
	{ immediate: true },
)

const visibleColumns = computed(() =>
	isNarrow.value ? columns.value.filter((column) => column.key === activeKey.value) : columns.value,
)

// Only the status board maps columns to lifecycle moves; other groupings are views.
const dragEnabled = computed(() => props.editable && props.groupBy === 'status' && !isNarrow.value)

const legalTargets = computed(() => {
	if (!dragging.value) return null
	const { task, from } = dragging.value
	return legalDropColumns(from, task.cycle_status, { canReview: isProjectOwner(task) })
})

function dropStateFor(key) {
	if (!legalTargets.value || key === dragging.value.from) return null
	return legalTargets.value.has(key) ? 'legal' : 'blocked'
}

function quickAddFor(column) {
	if (!props.editable) return null
	if (props.groupBy === 'status') return column.key === 'To Do' ? { ...props.quickAddDefaults } : null
	return { ...props.quickAddDefaults, ...column.defaults }
}

async function onDragEnd({ task, from, to }) {
	dragging.value = null
	const toStatus = resolveDragMove(from, to, task.cycle_status)
	if (toStatus === null) return

	if (toStatus === undefined) {
		showToast({
			title: "That move isn't allowed",
			text: blockedDragHint(task.cycle_status) || `A task can't go from ${labelOf(from)} to ${labelOf(to)} directly.`,
			icon: 'lucide-x',
			iconClasses: 'text-ink-red-7',
		})
		emit('refresh')
		return
	}

	emit('patch', task.name, { cycle_status: toStatus })
	try {
		if (toStatus === 'In Progress' && ['Created', 'Assigned'].includes(task.cycle_status)) await startWork(task.name)
		else await callForTask(task.name, 'ob_projects.api.lifecycle.transition_task', { task_name: task.name, to_status: toStatus })
		track('task_transitioned', { from_status: task.cycle_status, to_status: toStatus, via: 'drag' })
		emitChange('task', task.name)
	} catch (error) {
		showToast({ title: "Couldn't move the task", text: error.message, icon: 'lucide-x', iconClasses: 'text-ink-red-7' })
		emit('refresh')
	}
}

function labelOf(key) {
	return STATUS_GROUPS.find((group) => group.key === key)?.label || key
}
</script>
