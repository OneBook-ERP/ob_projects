<template>
	<div class="p-6">
		<div v-if="!(radar.data || []).length" class="text-sm text-ink-gray-5">Nothing on the radar.</div>
		<div v-for="task in radar.data || []" :key="task.name" class="mb-2 rounded border border-outline-gray-2 p-3">
			<div class="flex items-center justify-between">
				<span class="text-sm font-medium text-ink-gray-9">{{ task.subject }}</span>
				<Badge v-if="task.bounce_count" :label="`${task.bounce_count} bounces`" theme="red" variant="subtle" />
			</div>
			<Badge :label="task.cycle_status" theme="gray" variant="subtle" size="sm" />
		</div>
	</div>
</template>

<script setup>
import { useCall, Badge } from 'frappe-ui'

const radar = useCall({
	url: '/api/v2/method/ob_projects.api.boards.get_standup_radar',
	method: 'GET',
	immediate: true,
})
</script>
