<template>
	<article class="flex flex-col gap-2 rounded-6 border border-outline-gray-2 p-3">
		<header class="flex items-start gap-2">
			<Icon icon="lucide-target" class="mt-2 size-4 shrink-0 text-ink-gray-5" />
			<div class="min-w-0 flex-1">
				<FormControl v-model="goal.title" placeholder="What should be closed this week" :aria-label="'Goal title'" @update:model-value="emit('change')" />
			</div>
			<div v-if="!tasks.length" class="w-20" title="Hours for a goal with no tasks; tasks carry their own">
				<FormControl v-model="goal.planned_hours" type="number" min="0" step="0.5" aria-label="Hours for this goal" @update:model-value="emit('change')" />
			</div>
			<span v-else class="mt-2 text-sm tabular-nums text-ink-gray-5">{{ taskHours }}h</span>
			<Button variant="ghost" icon="lucide-trash-2" :label="`Remove goal ${goal.title}`" @click="emit('remove')" />
		</header>
		<Chip v-if="goal.carried_over" tone="amber" label="Carried over" class="self-start" />

		<ul v-if="tasks.length" class="ml-6 divide-y divide-outline-gray-1 rounded-5 border border-outline-gray-1">
			<PlanTaskRow v-for="item in tasks" :key="item.name" :item="item" @change="emit('change')" @remove="emit('remove-task', item)" />
		</ul>

		<div class="ml-6 flex flex-wrap items-center gap-2">
			<div v-if="candidates.length" class="w-64">
				<Picker :model-value="null" :options="candidateOptions" placeholder="Add an open task…" @update:model-value="(name) => name && emit('add-task', name)" />
			</div>
			<Button variant="ghost" icon-left="lucide-plus" label="New task" @click="emit('new-task')" />
			<Button v-if="!tasks.length && goal.title" variant="ghost" icon-left="lucide-square-check" label="Make it a task" @click="emit('make-task')" />
		</div>
	</article>
</template>

<script setup>
import { computed } from 'vue'
import { Button, FormControl, Icon } from 'frappe-ui'
import Chip from '@/components/ui/Chip.vue'
import Picker from '@/components/ui/Picker.vue'
import PlanTaskRow from '@/components/week/PlanTaskRow.vue'

const props = defineProps({
	goal: { type: Object, required: true },
	tasks: { type: Array, default: () => [] },
	candidates: { type: Array, default: () => [] },
})
const emit = defineEmits(['change', 'remove', 'add-task', 'remove-task', 'new-task', 'make-task'])

const taskHours = computed(() => props.tasks.reduce((sum, item) => sum + Number(item.planned_hours || 0), 0))
const candidateOptions = computed(() => props.candidates.map((card) => ({ label: card.subject, value: card.name })))
</script>
