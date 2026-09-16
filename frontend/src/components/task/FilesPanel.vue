<template>
	<div class="flex flex-col gap-4">
		<FileUploader
			v-if="detail.can_edit"
			:upload-args="{ doctype: 'Task', docname: detail.task.name, private: true }"
			@success="onUploaded"
			@failure="onFailed"
		>
			<template #default="{ openFileSelector, uploading, progress }">
				<button
					type="button"
					class="flex w-full flex-col items-center gap-1 rounded-lg border border-dashed border-outline-gray-3 px-4 py-6 text-base text-ink-gray-7 transition-colors hover:bg-surface-gray-1 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3 disabled:cursor-wait"
					:disabled="uploading"
					@click="openFileSelector"
				>
					<Icon icon="upload" class="size-5 text-ink-gray-5" />
					<span>{{ uploading ? `Uploading… ${progress}%` : 'Upload a file' }}</span>
					<span class="text-sm text-ink-gray-4">Private to your team</span>
				</button>
			</template>
		</FileUploader>

		<ul v-if="detail.attachments.length" class="divide-y divide-outline-gray-1">
			<li v-for="file in detail.attachments" :key="file.name" class="flex items-center gap-3 py-2.5">
				<Icon icon="file" class="size-4 shrink-0 text-ink-gray-5" />
				<a :href="file.file_url" target="_blank" rel="noopener" class="min-w-0 flex-1 truncate text-base text-ink-gray-8 hover:underline">
					{{ file.file_name }}
				</a>
				<span class="shrink-0 text-sm tabular-nums text-ink-gray-5">{{ formatSize(file.file_size) }} · {{ timeAgo(file.creation) }}</span>
			</li>
		</ul>
		<p v-else class="text-base text-ink-gray-5">No files attached.</p>
	</div>
</template>

<script setup>
import { FileUploader } from 'frappe-ui'
import { showToast } from '@/utils/toast'
import Icon from '@/components/Icon.vue'
import { emitChange } from '@/realtime'
import { timeAgo } from '@/design/dates'

const props = defineProps({ detail: { type: Object, required: true } })

function onUploaded(file) {
	showToast({ title: 'File attached', text: file?.file_name, icon: 'check' })
	emitChange('task', props.detail.task.name)
}

function onFailed(error) {
	showToast({ title: "Couldn't upload the file", text: error?.message || String(error || ''), icon: 'x', iconClasses: 'text-ink-red-4' })
}

function formatSize(bytes) {
	if (!bytes) return '—'
	if (bytes < 1024) return `${bytes} B`
	if (bytes < 1024 * 1024) return `${Math.round(bytes / 1024)} KB`
	return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}
</script>
