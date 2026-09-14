<template>
	<Autocomplete
		:options="options"
		:model-value="modelValue"
		:placeholder="placeholder"
		:label="label"
		@update:model-value="select"
	/>
</template>

<script setup>
// Autocomplete emits the whole option object; everything in this app stores the plain value.
import { Autocomplete } from 'frappe-ui'

defineProps({
	modelValue: { type: [String, Number], default: null },
	options: { type: Array, default: () => [] },
	placeholder: { type: String, default: '' },
	label: { type: String, default: undefined },
})
const emit = defineEmits(['update:modelValue'])

function select(option) {
	emit('update:modelValue', option && typeof option === 'object' ? option.value : (option ?? null))
}
</script>
