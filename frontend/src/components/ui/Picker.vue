<template>
	<Combobox
		class="w-full"
		trigger="button"
		:options="options"
		:model-value="modelValue"
		:placeholder="placeholder"
		:label="label"
		:disabled="disabled"
		@update:model-value="(value) => emit('update:modelValue', value ?? null)"
	/>
</template>

<script setup>
import { Combobox } from 'frappe-ui'

defineProps({
	modelValue: { type: [String, Number], default: null },
	options: { type: Array, default: () => [] },
	placeholder: { type: String, default: '' },
	label: { type: String, default: undefined },
	disabled: { type: Boolean, default: false },
})
const emit = defineEmits(['update:modelValue'])
</script>
