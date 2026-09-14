<template>
	<div class="w-64 shrink-0">
		<div class="mb-2 text-sm font-semibold text-ink-gray-7">
			{{ title }} <span class="text-ink-gray-4">({{ tasks.length }})</span>
		</div>
		<Draggable
			:list="tasks"
			:group="dragGroup"
			item-key="name"
			class="flex min-h-[40px] flex-col gap-2"
			:data-column-title="title"
			@end="onDragEnd"
		>
			<template #item="{ element: task }">
				<TaskCard :task="task" />
			</template>
		</Draggable>
	</div>
</template>

<script setup>
import Draggable from 'vuedraggable'
import { toast } from 'frappe-ui'
import TaskCard from './TaskCard.vue'
import { resolveDragMove } from '../utils/kanban'

const props = defineProps({
	title: { type: String, required: true },
	tasks: { type: Array, required: true },
	dragGroup: { type: String, default: 'kanban-tasks' },
})

const emit = defineEmits(['moved'])

function onDragEnd(event) {
	const fromColumn = event.from?.dataset?.columnTitle
	const toColumn = event.to?.dataset?.columnTitle
	const task = event.item?.__draggable_context?.element
	if (!task || !fromColumn || !toColumn) return

	const toStatus = resolveDragMove(fromColumn, toColumn, task.cycle_status)

	if (toStatus === null) return // same-column reorder, no-op

	if (toStatus === undefined) {
		toast({
			title: 'That move isn\'t allowed',
			text: `A task can't go from ${fromColumn} to ${toColumn} directly.`,
			icon: 'x',
			iconClasses: 'text-red-600',
		})
		emit('moved') // ask the parent to refetch, which snaps the card back to its real column
		return
	}

	fetch('/api/v2/method/ob_projects.api.lifecycle.transition_task', {
		method: 'POST',
		headers: {
			'Content-Type': 'application/json',
			'X-Frappe-CSRF-Token': window.csrf_token,
		},
		body: JSON.stringify({ task_name: task.name, to_status: toStatus }),
	})
		.then((res) => {
			if (!res.ok) throw new Error('Transition failed')
			emit('moved')
		})
		.catch(() => {
			toast({
				title: 'Could not update task',
				text: 'The task has been reset to its previous column.',
				icon: 'x',
				iconClasses: 'text-red-600',
			})
			emit('moved')
		})
}
</script>
