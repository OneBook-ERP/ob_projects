<template>
	<div class="rounded border border-outline-gray-2 p-3">
		<div class="flex items-center justify-between">
			<span class="text-sm font-medium text-ink-gray-9">{{ task.subject }}</span>
			<Badge v-if="task.bounce_count" :label="task.bounce_count" theme="red" variant="subtle" />
		</div>
		<div class="mt-1">
			<Badge :label="task.cycle_status" theme="gray" variant="subtle" size="sm" />
		</div>
	</div>
</template>

<script setup>
import { Badge } from 'frappe-ui'

defineProps({ task: { type: Object, required: true } })
</script>
