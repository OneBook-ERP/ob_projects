<template>
	<div class="min-w-0">
		<dt class="truncate text-xs text-ink-gray-5">{{ label }}</dt>
		<dd :class="['text-xl font-semibold tabular-nums', valueClass]">{{ value }}</dd>
	</div>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
	label: { type: String, required: true },
	value: { type: [String, Number], default: '–' },
	tone: { type: String, default: 'gray' },
})

const valueClass = computed(
	() => ({ red: 'text-ink-red-4', amber: 'text-ink-amber-3', green: 'text-ink-green-3', blue: 'text-ink-blue-3' })[props.tone] ||
		'text-ink-gray-9',
)
</script>
