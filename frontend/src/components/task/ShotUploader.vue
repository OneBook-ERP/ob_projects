<template>
	<div class="flex flex-col gap-2">
		<FileUploader
			file-types="image/*"
			private
			@success="onUploaded"
			@failure="onFailed"
		>
			<template #default="{ openFileSelector, uploading, progress }">
				<button
					type="button"
					:class="[
						'flex w-full flex-col items-center gap-1 rounded-6 border border-dashed px-4 py-4 text-sm transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3 disabled:cursor-wait',
						dropping ? 'border-outline-gray-4 bg-surface-gray-2 text-ink-gray-8' : 'border-outline-gray-3 text-ink-gray-6 hover:bg-surface-gray-1',
					]"
					:disabled="uploading"
					@click="openFileSelector"
					@dragover.prevent="dropping = true"
					@dragleave="dropping = false"
					@drop.prevent="onDrop"
				>
					<Icon icon="lucide-image" class="size-5 text-ink-gray-5" />
					<span>{{ uploading ? `Uploading… ${progress}%` : 'Paste, drop or pick a screenshot' }}</span>
					<span class="text-xs text-ink-gray-4">Shows the deviation better than a paragraph does</span>
				</button>
			</template>
		</FileUploader>

		<ul v-if="shots.length" class="flex flex-wrap gap-2">
			<li v-for="shot in shots" :key="shot.name" class="relative">
				<a :href="shot.file_url" target="_blank" rel="noopener" :title="shot.file_name">
					<img :src="shot.file_url" :alt="shot.file_name" class="size-20 rounded-5 border border-outline-gray-2 object-cover" />
				</a>
				<button
					type="button"
					class="absolute -right-1.5 -top-1.5 grid size-5 place-items-center rounded-full bg-surface-gray-8 text-white shadow focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
					:aria-label="`Remove ${shot.file_name}`"
					@click="remove(shot)"
				>
					<Icon icon="lucide-x" class="size-3" />
				</button>
			</li>
		</ul>
	</div>
</template>

<script setup>
import { onBeforeUnmount, onMounted, ref } from 'vue'
import { FileUploader, Icon, upload as uploadFile } from 'frappe-ui'
import { call } from '@/api'
import { showToast } from '@/utils/toast'

// The files are uploaded attached to nothing; the transition that follows
// re-homes them onto the log row it writes, so a send-back that is cancelled
// leaves them loose rather than on the task.
const shots = defineModel({ type: Array, default: () => [] })

const dropping = ref(false)

// A screenshot is nearly always on the clipboard, so paste is the main way in.
function onPaste(event) {
	const images = [...(event.clipboardData?.files || [])].filter((file) => file.type.startsWith('image/'))
	if (!images.length) return
	event.preventDefault()
	upload(images)
}

onMounted(() => document.addEventListener('paste', onPaste))
onBeforeUnmount(() => document.removeEventListener('paste', onPaste))

function onDrop(event) {
	dropping.value = false
	upload([...(event.dataTransfer?.files || [])].filter((file) => file.type.startsWith('image/')))
}

async function upload(files) {
	// Pasted and dropped files skip the picker, so they go straight to the upload API.
	for (const file of files) {
		try {
			onUploaded(await uploadFile(file, { private: true }))
		} catch (error) {
			onFailed(error)
		}
	}
}

function onUploaded(file) {
	if (file?.name) shots.value = [...shots.value, file]
}

function onFailed(error) {
	showToast({
		title: "Couldn't upload the screenshot",
		text: error?.message || String(error || ''),
		icon: 'lucide-x',
		iconClasses: 'text-ink-red-7',
	})
}

async function remove(shot) {
	shots.value = shots.value.filter((row) => row.name !== shot.name)
	// Nothing points at it yet, so take it off the server rather than leaving it.
	try {
		await call('frappe.client.delete', { doctype: 'File', name: shot.name })
	} catch {
		// It will stay loose and unattached; not worth telling anyone about.
	}
}
</script>
