<template>
	<div class="p-6">
		<div v-if="!(day.data || []).length" class="text-sm text-ink-gray-5">Nothing scheduled for today.</div>
		<div v-for="task in day.data || []" :key="task.name" class="mb-2 rounded border border-outline-gray-2 p-3">
			<div class="text-sm font-medium text-ink-gray-9">{{ task.subject }}</div>
			<div class="text-xs text-ink-gray-5">
				{{ formatTime(task.planned_start) }} – {{ formatTime(task.planned_end) }}
			</div>
		</div>
	</div>
</template>

<script setup>
import { useCall } from 'frappe-ui'

const today = new Date().toISOString().slice(0, 10)

const day = useCall({
	url: '/api/v2/method/ob_projects.api.boards.get_my_day',
	method: 'GET',
	params: { date: today },
	immediate: true,
})

function formatTime(value) {
	if (!value) return '—'
	return new Date(value.replace(' ', 'T')).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
}
</script>
