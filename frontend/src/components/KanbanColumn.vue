<template>
	<div class="w-64 shrink-0">
		<div class="mb-2 text-sm font-semibold text-ink-gray-7">
			{{ title }} <span class="text-ink-gray-4">({{ tasks.length }})</span>
		</div>
		<div class="flex flex-col gap-2">
			<TaskCard v-for="task in tasks" :key="task.name" :task="task" />
		</div>
	</div>
</template>

<script setup>
import TaskCard from './TaskCard.vue'

defineProps({
	title: { type: String, required: true },
	tasks: { type: Array, required: true },
})
</script>
