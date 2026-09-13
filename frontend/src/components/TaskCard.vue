<template>
	<div class="rounded border border-outline-gray-2 p-3">
		<div class="flex items-center justify-between">
			<span class="text-sm font-medium text-ink-gray-9">{{ task.subject }}</span>
			<span
				v-if="task.bounce_count"
				class="rounded-full bg-surface-red-2 px-2 py-0.5 text-xs text-red-700"
			>
				{{ task.bounce_count }}
			</span>
		</div>
		<div class="mt-1 text-xs text-ink-gray-5">{{ task.cycle_status }}</div>
	</div>
</template>

<script setup>
defineProps({ task: { type: Object, required: true } })
</script>
