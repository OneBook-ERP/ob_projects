<template>
	<div class="p-6">
		<div class="mb-6 grid grid-cols-3 gap-4">
			<div class="rounded border border-outline-gray-2 p-4">
				<div class="text-2xl font-semibold text-ink-gray-9">{{ summary.data?.due_today ?? '-' }}</div>
				<div class="text-xs text-ink-gray-5">Due today</div>
			</div>
			<div class="rounded border border-outline-gray-2 p-4">
				<div class="text-2xl font-semibold text-ink-gray-9">{{ summary.data?.overdue ?? '-' }}</div>
				<div class="text-xs text-ink-gray-5">Overdue</div>
			</div>
			<div class="rounded border border-outline-gray-2 p-4">
				<div class="text-2xl font-semibold text-ink-gray-9">{{ summary.data?.completion_pct ?? '-' }}%</div>
				<div class="text-xs text-ink-gray-5">Completed today</div>
			</div>
		</div>
		<div class="rounded border border-dashed border-outline-gray-2 p-4 text-sm text-ink-gray-5">
			Streak tracking coming in a later phase.
		</div>
	</div>
</template>

<script setup>
import { useCall } from 'frappe-ui'

const summary = useCall({
	url: '/api/v2/method/ob_projects.api.boards.get_home_summary',
	method: 'GET',
	immediate: true,
})
</script>
