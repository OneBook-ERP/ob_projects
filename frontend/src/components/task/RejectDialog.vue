<template>
	<Dialog v-model="open" :options="{ title, size: 'md' }">
		<template #body-content>
			<p v-if="message" class="mb-3 text-sm text-ink-gray-6">{{ message }}</p>
			<FormControl v-model="reason" type="textarea" :label="label" :placeholder="placeholder" :rows="4" />
		</template>
		<template #actions="{ close }">
			<div class="flex justify-end gap-2">
				<Button label="Cancel" @click="close" />
				<Button
					:theme="confirmTheme"
					variant="solid"
					:label="confirmLabel"
					:disabled="!optional && !reason.trim()"
					:loading="saving"
					@click="$emit('confirm', reason.trim())"
				/>
			</div>
		</template>
	</Dialog>
</template>

<script setup>
import { ref, watch } from 'vue'
import { Button, Dialog, FormControl } from 'frappe-ui'

defineProps({
	title: { type: String, default: 'Send back for changes' },
	message: { type: String, default: '' },
	label: { type: String, default: 'What needs to change?' },
	placeholder: { type: String, default: 'Be specific — this goes straight to the assignee.' },
	confirmLabel: { type: String, default: 'Send back' },
	confirmTheme: { type: String, default: 'red' },
	// When true the text may be left empty.
	optional: { type: Boolean, default: false },
	saving: { type: Boolean, default: false },
})
defineEmits(['confirm'])

const open = defineModel('open', { type: Boolean, default: false })
const reason = ref('')

watch(open, (isOpen) => {
	if (isOpen) reason.value = ''
})
</script>
