<template>
	<component
		:is="to ? RouterLink : 'div'"
		:to="to || undefined"
		:class="[
			'flex min-w-0 flex-col gap-1 rounded-lg border border-outline-gray-2 bg-surface-white p-4',
			to && 'transition-colors hover:border-outline-gray-3 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3',
		]"
	>
		<span class="text-xs font-medium text-ink-gray-5">{{ label }}</span>
		<span :class="['text-2xl font-semibold tabular-nums', valueClass]">{{ value }}</span>
		<span v-if="hint" class="text-xs text-ink-gray-5">{{ hint }}</span>
		<slot />
	</component>
</template>

<script setup>
import { computed } from 'vue'
import { RouterLink } from 'vue-router'

const props = defineProps({
	label: { type: String, required: true },
	value: { type: [String, Number], default: '–' },
	hint: { type: String, default: '' },
	tone: { type: String, default: 'gray' },
	to: { type: [String, Object], default: null },
})

const valueClass = computed(
	() => ({ red: 'text-ink-red-4', amber: 'text-ink-amber-3', green: 'text-ink-green-3' })[props.tone] || 'text-ink-gray-9',
)
</script>
