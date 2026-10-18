<template>
	<div class="min-w-0">
		<dt class="truncate text-xs text-ink-gray-5">{{ label }}</dt>
		<dd :class="['text-2xl font-semibold tabular-nums', valueClass]">{{ value }}</dd>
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
	() => ({ red: 'text-ink-red-7', amber: 'text-ink-amber-5', green: 'text-ink-green-5', blue: 'text-ink-blue-5' })[props.tone] ||
		'text-ink-gray-9',
)
</script>
