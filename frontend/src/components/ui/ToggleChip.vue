<template>
	<button
		type="button"
		:aria-pressed="modelValue"
		:class="[
			'inline-flex h-7 items-center gap-1.5 rounded-md border px-2.5 text-sm transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3',
			modelValue
				? 'border-outline-gray-4 bg-surface-gray-3 font-medium text-ink-gray-9'
				: 'border-outline-gray-2 bg-surface-white text-ink-gray-6 hover:bg-surface-gray-2',
		]"
		@click="$emit('update:modelValue', !modelValue)"
	>
		<Icon v-if="icon" :icon="icon" class="size-3.5" />
		{{ label }}
	</button>
</template>

<script setup>
import Icon from '@/components/Icon.vue'

defineProps({
	modelValue: { type: Boolean, default: false },
	label: { type: String, required: true },
	icon: { type: String, default: null },
})
defineEmits(['update:modelValue'])
</script>
