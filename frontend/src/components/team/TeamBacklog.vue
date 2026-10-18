<template>
	<aside
		:class="[
			'flex min-h-0 flex-col border-l bg-surface-base transition-colors',
			dropping ? 'border-outline-green-3 bg-surface-green-1' : 'border-outline-gray-2',
		]"
		aria-labelledby="backlog-heading"
		@dragover="onDragOver"
		@dragleave="onDragLeave"
		@drop.prevent="onDrop"
	>
		<header class="flex flex-col gap-2 border-b border-outline-gray-2 px-4 py-3">
			<div class="flex items-center justify-between">
				<h2 id="backlog-heading" class="text-base-semibold text-ink-gray-8">Backlog</h2>
				<span class="text-sm text-ink-gray-5">{{ dropping ? 'Drop to unschedule' : 'Drag onto a timeline' }}</span>
			</div>
			<TabButtons v-model="tab" :options="[{ label: `Unassigned · ${backlog.unassigned.length}`, value: 'unassigned' }, { label: `Not scheduled · ${backlog.unscheduled.length}`, value: 'unscheduled' }]" />
			<TextInput v-model="search" placeholder="Filter tasks" aria-label="Filter backlog" />
		</header>
		<ul v-if="items.length" class="flex min-h-0 flex-1 flex-col gap-2 overflow-y-auto p-3">
			<li
				v-for="task in items"
				:key="task.name"
				draggable="true"
				class="cursor-grab rounded-5 border border-outline-gray-2 bg-surface-base p-2.5 shadow-sm active:cursor-grabbing"
				@dragstart="startScheduleDrag($event, { task, durationMin: sizeDuration(task) })"
				@dragend="endScheduleDrag"
			>
				<button type="button" class="w-full text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3" @click="openTask(task.name)">
					<span class="flex items-center gap-2">
						<StatusDot :status="task.cycle_status" />
						<UserAvatar v-if="task.assignees?.length" :person="task.assignees[0]" size="sm" class="ml-auto" />
					</span>
					<span class="mt-1 block text-base-medium leading-snug text-ink-gray-9">{{ task.subject }}</span>
				</button>
				<span class="mt-1.5 flex flex-wrap gap-1">
					<Chip :label="task.customer_short_name || task.project_name" icon="lucide-briefcase" />
					<Chip icon="lucide-timer" :label="formatDuration(sizeDuration(task))" :title="task.task_size ? `Size ${task.task_size}` : 'No size — books an hour'" />
					<Chip v-if="dueInfo(task.exp_end_date)" :tone="dueInfo(task.exp_end_date).tone" icon="lucide-calendar" :label="dueInfo(task.exp_end_date).label" />
					<!-- Unfiled work shows in every team's backlog, so say which it is. -->
					<Chip v-if="!task.ob_team" tone="amber" icon="lucide-users-round" label="No team" />
				</span>
			</li>
		</ul>
		<p v-else class="m-3 rounded-5 border border-dashed border-outline-gray-2 px-3 py-6 text-center text-sm text-ink-gray-4">
			{{ search ? 'No tasks match.' : tab === 'unassigned' ? 'Every open task has someone on it.' : 'Every assigned task has a time.' }}
		</p>
	</aside>
</template>

<script setup>
import { computed, ref } from 'vue'
import { TabButtons, TextInput } from 'frappe-ui'
import Chip from '@/components/ui/Chip.vue'
import StatusDot from '@/components/ui/StatusDot.vue'
import UserAvatar from '@/components/ui/UserAvatar.vue'
import { endScheduleDrag, scheduleDrag, startScheduleDrag } from '@/composables/useScheduleDrag'
import { useTaskDrawer } from '@/composables/useTaskDrawer'
import { dueInfo } from '@/design/dates'
import { formatDuration, sizeDuration } from '@/design/schedule'

const props = defineProps({ backlog: { type: Object, required: true } })
const emit = defineEmits(['unschedule'])

const { openTask } = useTaskDrawer()
const tab = ref('unassigned')
const search = ref('')
const dropping = ref(false)

// A block dragged off the timeline and dropped here goes back to the backlog:
// the task keeps its people, it just loses its time.
function scheduledDrag() {
	const drag = scheduleDrag.value
	return drag?.block && !drag.block.locked ? drag : null
}

function onDragOver(event) {
	if (!scheduledDrag()) return
	event.preventDefault()
	event.dataTransfer.dropEffect = 'move'
	dropping.value = true
}

function onDragLeave(event) {
	if (!event.currentTarget.contains(event.relatedTarget)) dropping.value = false
}

function onDrop() {
	const drag = scheduledDrag()
	dropping.value = false
	endScheduleDrag()
	if (drag) emit('unschedule', drag.block)
}

const items = computed(() => {
	const text = search.value.trim().toLowerCase()
	return props.backlog[tab.value].filter(
		(task) => !text || `${task.subject} ${task.project_name}`.toLowerCase().includes(text),
	)
})
</script>
