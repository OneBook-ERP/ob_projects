<template>
	<section v-if="notes.length || detail.can_edit" class="mb-5 flex flex-col gap-2" aria-labelledby="voice-notes">
		<h3 id="voice-notes" class="text-sm-medium text-ink-gray-6">Voice notes</h3>
		<ul v-if="notes.length" class="flex flex-col gap-2">
			<li v-for="note in notes" :key="note.name" class="flex flex-wrap items-center gap-2 rounded-5 border border-outline-gray-2 px-3 py-2">
				<Icon icon="lucide-mic" class="size-4 shrink-0 text-ink-gray-5" />
				<audio :src="note.file_url" controls preload="metadata" class="h-8 min-w-0 flex-1" />
				<span class="text-sm text-ink-gray-5">{{ authorName(note.owner) }} · {{ timeAgo(note.creation) }}</span>
			</li>
		</ul>
		<VoiceRecorder v-if="detail.can_edit" v-model="recording" :label="notes.length ? 'Add another voice note' : 'Record a voice note'">
			<template #actions>
				<Button variant="solid" label="Save" :loading="saving" @click="save" />
			</template>
		</VoiceRecorder>
	</section>
</template>

<script setup>
import { computed, ref } from 'vue'
import { Button, Icon, upload } from 'frappe-ui'
import VoiceRecorder from '@/components/task/VoiceRecorder.vue'
import { timeAgo } from '@/design/dates'
import { isVoiceNote } from '@/design/voice'
import { emitChange } from '@/realtime'
import { meta, useMeta } from '@/stores/meta'
import { showToast } from '@/utils/toast'

const props = defineProps({ detail: { type: Object, required: true } })

useMeta()
const recording = ref(null)
const saving = ref(false)
// Oldest first: a note answering an earlier one reads in order.
const notes = computed(() => props.detail.attachments.filter(isVoiceNote).slice().reverse())

function authorName(user) {
	return meta.users.find((person) => person.user === user)?.full_name || user
}

async function save() {
	saving.value = true
	try {
		await upload(recording.value, { private: true, doctype: 'Task', docname: props.detail.task.name })
		recording.value = null
		showToast({ title: 'Voice note saved', icon: 'lucide-check' })
		emitChange('task', props.detail.task.name)
	} catch (error) {
		showToast({ title: "Couldn't save the voice note", text: error?.message || String(error || ''), icon: 'lucide-x', iconClasses: 'text-ink-red-7' })
	} finally {
		saving.value = false
	}
}
</script>
