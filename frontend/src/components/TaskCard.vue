<template>
	<div
		class="cursor-pointer rounded border border-outline-gray-2 p-3 hover:border-outline-gray-3"
		@click="detailOpen = true"
	>
		<div class="flex items-center justify-between">
			<span class="text-sm font-medium text-ink-gray-9">{{ task.subject }}</span>
			<Badge v-if="task.bounce_count" :label="task.bounce_count" theme="red" variant="subtle" />
		</div>
		<div class="mt-1">
			<Badge :label="task.cycle_status" theme="gray" variant="subtle" size="sm" />
		</div>
	</div>
	<TaskDetailDialog v-model:open="detailOpen" :task-name="detailOpen ? task.name : null" />
</template>

<script setup>
import { ref } from 'vue'
import { Badge } from 'frappe-ui'
import TaskDetailDialog from './TaskDetailDialog.vue'

defineProps({ task: { type: Object, required: true } })

const detailOpen = ref(false)
</script>
