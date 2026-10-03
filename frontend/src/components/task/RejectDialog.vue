<template>
	<Dialog v-model="open" :options="{ title, size: 'md' }">
		<template #body-content>
			<p v-if="message" class="mb-3 text-sm text-ink-gray-6">{{ message }}</p>
			<div class="flex flex-col gap-3">
				<FormControl v-model="reason" type="textarea" :label="label" :placeholder="placeholder" :rows="4" />
				<ShotUploader v-if="shots" v-model="pictures" />
			</div>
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
					@click="$emit('confirm', reason.trim(), pictures.map((shot) => shot.name))"
				/>
			</div>
		</template>
	</Dialog>
</template>

<script setup>
import { ref, watch } from 'vue'
import { Button, Dialog, FormControl } from 'frappe-ui'
import ShotUploader from './ShotUploader.vue'

defineProps({
	title: { type: String, default: 'Send back for changes' },
	message: { type: String, default: '' },
	label: { type: String, default: 'What needs to change?' },
	placeholder: { type: String, default: 'Be specific — this goes straight to the assignee.' },
	confirmLabel: { type: String, default: 'Send back' },
	confirmTheme: { type: String, default: 'red' },
	// When true the text may be left empty.
	optional: { type: Boolean, default: false },
	// Screenshots of what is wrong travel with the feedback.
	shots: { type: Boolean, default: true },
	saving: { type: Boolean, default: false },
})
defineEmits(['confirm'])

const open = defineModel('open', { type: Boolean, default: false })
const reason = ref('')
const pictures = ref([])

watch(open, (isOpen) => {
	if (!isOpen) return
	reason.value = ''
	pictures.value = []
})
</script>
