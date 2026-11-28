<template>
	<div class="flex flex-col gap-1.5">
		<p v-if="!supported" class="text-sm text-ink-gray-5">This browser can't record audio.</p>

		<div v-else-if="state === 'recording'" class="flex items-center gap-3 rounded-5 border border-outline-red-3 bg-surface-red-1 px-3 py-2" role="status">
			<span class="size-2.5 animate-pulse rounded-full bg-red-500" aria-hidden="true" />
			<span class="text-sm-medium tabular-nums text-ink-red-7">Recording {{ clock(elapsed) }} / {{ clock(MAX_VOICE_SECONDS) }}</span>
			<span class="flex-1" />
			<Button variant="ghost" label="Cancel" @click="cancel" />
			<Button variant="solid" icon-left="lucide-square" label="Stop" @click="stop" />
		</div>

		<div v-else-if="file" class="flex flex-wrap items-center gap-2 rounded-5 border border-outline-gray-2 px-3 py-2">
			<Icon icon="lucide-mic" class="size-4 shrink-0 text-ink-gray-5" />
			<audio :src="previewUrl" controls preload="metadata" class="h-8 min-w-0 flex-1" />
			<span class="text-sm tabular-nums text-ink-gray-5">{{ clock(elapsed) }}</span>
			<Button variant="ghost" icon="lucide-rotate-ccw" label="Record again" @click="start" />
			<Button variant="ghost" icon="lucide-trash-2" label="Remove voice note" @click="clear" />
			<slot name="actions" />
		</div>

		<Button v-else class="self-start" icon-left="lucide-mic" :label="label" :loading="state === 'asking'" @click="start" />
		<p v-if="error" class="text-sm text-ink-red-7">{{ error }}</p>
	</div>
</template>

<script setup>
import { onBeforeUnmount, ref } from 'vue'
import { Button, Icon } from 'frappe-ui'
import { canRecord, clock, MAX_VOICE_SECONDS, recordingFormat, voiceNoteFile } from '@/design/voice'

defineProps({
	label: { type: String, default: 'Record a voice note' },
})
// The recorded note, as a File ready to upload; null until one is kept.
const file = defineModel({ type: Object, default: null })

const supported = canRecord()
const state = ref('idle')
const elapsed = ref(0)
const error = ref('')
const previewUrl = ref('')
let recorder = null
let stream = null
let chunks = []
let timer = null
let discard = false

async function start() {
	error.value = ''
	clear()
	state.value = 'asking'
	try {
		stream = await navigator.mediaDevices.getUserMedia({ audio: true })
	} catch (cause) {
		state.value = 'idle'
		error.value =
			cause?.name === 'NotAllowedError'
				? 'Microphone access was blocked. Allow it in the browser’s site settings and try again.'
				: 'No microphone could be opened.'
		return
	}
	const format = recordingFormat()
	recorder = new MediaRecorder(stream, format.mime ? { mimeType: format.mime } : undefined)
	chunks = []
	discard = false
	recorder.ondataavailable = (event) => event.data.size && chunks.push(event.data)
	recorder.onstop = () => finish(format.extension)
	recorder.start()
	state.value = 'recording'
	elapsed.value = 0
	timer = setInterval(() => {
		elapsed.value += 1
		if (elapsed.value >= MAX_VOICE_SECONDS) stop()
	}, 1000)
}

function stop() {
	if (recorder?.state === 'recording') recorder.stop()
}

function cancel() {
	discard = true
	stop()
}

function finish(extension) {
	clearInterval(timer)
	stream?.getTracks().forEach((track) => track.stop())
	state.value = 'idle'
	if (discard || !chunks.length) return
	const blob = new Blob(chunks, { type: recorder.mimeType || chunks[0].type })
	file.value = voiceNoteFile(blob, extension)
	previewUrl.value = URL.createObjectURL(blob)
}

function clear() {
	if (previewUrl.value) URL.revokeObjectURL(previewUrl.value)
	previewUrl.value = ''
	file.value = null
}

// Closing a dialog mid-recording must still release the microphone.
onBeforeUnmount(() => {
	discard = true
	stop()
	stream?.getTracks().forEach((track) => track.stop())
	clear()
})
</script>
