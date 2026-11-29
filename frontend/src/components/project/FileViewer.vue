<template>
	<aside
		v-if="file"
		class="fixed inset-0 z-40 flex flex-col bg-surface-base sm:static sm:inset-auto sm:z-auto sm:w-[min(560px,48%)] sm:shrink-0 sm:border-l sm:border-outline-gray-2"
		:aria-label="`Preview of ${file.file_name}`"
		tabindex="-1"
		@keydown.left.prevent="step(-1)"
		@keydown.right.prevent="step(1)"
		@keydown.esc.prevent="close"
	>
		<header class="flex items-center gap-1 border-b border-outline-gray-2 px-3 py-2">
			<div class="min-w-0 flex-1 px-1">
				<p class="truncate text-base-medium text-ink-gray-9" :title="file.file_name">{{ file.file_name }}</p>
				<p class="truncate text-xs text-ink-gray-5">
					{{ index + 1 }} of {{ files.length }} · {{ file.source_label }} · {{ formatSize(file.file_size) }}
				</p>
			</div>
			<Button variant="ghost" icon="lucide-chevron-left" aria-label="Previous file" title="Previous (←)" :disabled="index <= 0" @click="step(-1)" />
			<Button variant="ghost" icon="lucide-chevron-right" aria-label="Next file" title="Next (→)" :disabled="index >= files.length - 1" @click="step(1)" />
			<a
				:href="file.file_url"
				:download="file.file_name"
				class="flex size-7 items-center justify-center rounded-5 text-ink-gray-7 hover:bg-surface-gray-2"
				:aria-label="`Download ${file.file_name}`"
				title="Download"
			>
				<Icon icon="lucide-download" class="size-4" />
			</a>
			<a
				:href="file.file_url"
				target="_blank"
				rel="noopener"
				class="flex size-7 items-center justify-center rounded-5 text-ink-gray-7 hover:bg-surface-gray-2"
				aria-label="Open in a new tab"
				title="Open in a new tab"
			>
				<Icon icon="lucide-external-link" class="size-4" />
			</a>
			<Button variant="ghost" icon="lucide-x" aria-label="Close preview" title="Close (Esc)" @click="close" />
		</header>

		<div class="flex min-h-0 flex-1 items-center justify-center overflow-auto bg-surface-gray-1">
			<img v-if="kind === 'image'" :src="file.file_url" :alt="file.file_name" class="max-h-full max-w-full object-contain" />
			<iframe v-else-if="kind === 'pdf'" :src="file.file_url" :title="file.file_name" class="size-full border-0 bg-surface-white" />
			<video v-else-if="kind === 'video'" :src="file.file_url" controls class="max-h-full max-w-full" />
			<audio v-else-if="kind === 'audio'" :src="file.file_url" controls class="w-4/5" />
			<pre v-else-if="kind === 'text'" class="size-full overflow-auto whitespace-pre-wrap p-4 text-sm text-ink-gray-8">{{ text }}</pre>
			<div v-else class="flex flex-col items-center gap-3 p-8 text-center">
				<Icon :icon="fileIcon(file.file_name)" class="size-10 text-ink-gray-4" />
				<p class="text-base text-ink-gray-7">No preview for this kind of file.</p>
				<a :href="file.file_url" :download="file.file_name" class="text-base-medium text-ink-gray-9 underline">Download it</a>
			</div>
		</div>
	</aside>
</template>

<script setup>
import { computed, nextTick, ref, watch } from 'vue'
import { Button, Icon } from 'frappe-ui'
import { fileIcon, formatSize, previewKind } from '@/design/files'

// Text files larger than this are offered for download instead of shown.
const TEXT_LIMIT = 512 * 1024

const props = defineProps({
	files: { type: Array, required: true },
	// The name of the file being shown, or nothing for a closed viewer.
	modelValue: { type: String, default: null },
})
const emit = defineEmits(['update:modelValue'])

const text = ref('')
const index = computed(() => props.files.findIndex((row) => row.name === props.modelValue))
const file = computed(() => props.files[index.value] || null)
const kind = computed(() => {
	const found = previewKind(file.value?.file_name)
	return found === 'text' && file.value.file_size > TEXT_LIMIT ? 'none' : found
})

watch(
	file,
	async (current, previous) => {
		text.value = ''
		if (current && kind.value === 'text') {
			const response = await fetch(current.file_url, { credentials: 'same-origin' }).catch(() => null)
			if (file.value === current) text.value = response?.ok ? await response.text() : "Couldn't load this file."
		}
		// Focus moves in when the viewer opens, so the arrow keys work straight away.
		if (current && !previous) {
			await nextTick()
			document.querySelector('[aria-label^="Preview of"]')?.focus()
		}
	},
	{ immediate: true },
)

function step(by) {
	const next = props.files[index.value + by]
	if (next) emit('update:modelValue', next.name)
}

function close() {
	emit('update:modelValue', null)
}
</script>
