<template>
	<section
		:class="[
			'flex max-h-full min-h-0 shrink-0 flex-col rounded-lg bg-surface-gray-1 transition',
			dropState === 'legal' && 'bg-surface-green-1 ring-2 ring-green-500',
			dropState === 'blocked' && 'opacity-50',
		]"
		:aria-label="`${column.label}, ${column.tasks.length} tasks`"
	>
		<header class="flex items-center gap-2 px-3 pb-2 pt-3">
			<span :class="['h-3.5 w-1 shrink-0 rounded-full', column.accent || 'bg-gray-300']" aria-hidden="true" />
			<UserAvatar v-if="column.person" :person="column.person" size="sm" />
			<h2 class="truncate text-base font-semibold text-ink-gray-8">{{ column.label }}</h2>
			<span class="ml-auto text-sm tabular-nums text-ink-gray-5">{{ column.tasks.length }}</span>
		</header>

		<div v-if="quickAdd" class="px-2 pb-2">
			<QuickAddRow :defaults="quickAdd" />
		</div>

		<Draggable
			:list="column.tasks"
			:group="{ name: 'ob-kanban', pull: draggable, put: draggable }"
			:disabled="!draggable"
			:data-column-key="column.key"
			item-key="name"
			ghost-class="opacity-40"
			class="flex min-h-16 flex-1 flex-col gap-2 overflow-y-auto px-2 pb-3"
			@start="onStart"
			@end="onEnd"
		>
			<template #item="{ element }">
				<TaskCard :task="element" :editable="editable" :show-project="showProject" :for-client="forClient" />
			</template>
			<template #footer>
				<p
					v-if="!column.tasks.length"
					class="rounded-md border border-dashed border-outline-gray-2 px-3 py-5 text-center text-sm text-ink-gray-4"
				>
					{{ dropState === 'legal' ? 'Drop to move here' : 'Nothing here' }}
				</p>
			</template>
		</Draggable>
	</section>
</template>

<script setup>
import Draggable from 'vuedraggable'
import UserAvatar from '@/components/ui/UserAvatar.vue'
import QuickAddRow from './QuickAddRow.vue'
import TaskCard from './TaskCard.vue'

const props = defineProps({
	column: { type: Object, required: true },
	draggable: { type: Boolean, default: false },
	// 'legal' | 'blocked' | null while a card is being dragged
	dropState: { type: String, default: null },
	quickAdd: { type: Object, default: null },
	editable: { type: Boolean, default: false },
	showProject: { type: Boolean, default: false },
	forClient: { type: Boolean, default: false },
})
const emit = defineEmits(['drag-start', 'drag-end'])

function taskFrom(event) {
	return event.item?.__draggable_context?.element
}

function onStart(event) {
	const task = taskFrom(event)
	if (task) emit('drag-start', { task, from: props.column.key })
}

function onEnd(event) {
	const task = taskFrom(event)
	if (!task) return
	emit('drag-end', { task, from: event.from?.dataset?.columnKey, to: event.to?.dataset?.columnKey })
}
</script>
