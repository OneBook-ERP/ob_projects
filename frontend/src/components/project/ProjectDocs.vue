<template>
	<div class="flex min-h-0 flex-1">
		<div class="min-h-0 min-w-0 flex-1 overflow-auto">
			<div class="mx-auto flex max-w-7xl flex-col gap-4 p-4 sm:p-6">
				<div class="flex flex-wrap items-center gap-2">
					<div class="w-full sm:w-64">
						<TextInput v-model="search" type="search" placeholder="Search files" aria-label="Search files">
							<template #prefix><Icon icon="lucide-search" class="size-4 text-ink-gray-5" /></template>
						</TextInput>
					</div>
					<div class="w-44">
						<Picker v-model="category" :options="categoryOptions" placeholder="Any category" />
					</div>
					<TabButtons v-model="source" :options="SOURCES" />
					<ToggleChip v-if="voiceCount" v-model="showVoice" icon="lucide-mic" :label="`Voice notes (${voiceCount})`" />
					<div class="ml-auto flex items-center gap-2">
						<div class="w-40">
							<Picker v-model="uploadAs" :options="CATEGORY_OPTIONS" placeholder="File as…" />
						</div>
						<FileUploader doctype="Project" :docname="project" private @success="onUploaded" @failure="onFailed">
							<template #default="{ openFileSelector, uploading, progress }">
								<Button variant="solid" icon-left="lucide-upload" :label="uploading ? `Uploading… ${progress}%` : 'Upload'" :disabled="uploading" @click="openFileSelector" />
							</template>
						</FileUploader>
					</div>
				</div>

				<ErrorState v-if="docs.status === 'error'" :error="docs.error" @retry="docs.reload" />
				<SkeletonList v-else-if="docs.status === 'loading'" :rows="6" />
				<EmptyState
					v-else-if="!files.length"
					icon="lucide-folder-open"
					:title="docs.data?.files.length ? 'No files match' : 'No documents yet'"
					:message="docs.data?.files.length ? 'Try another search, category or source.' : 'Upload the SoW, specs and sign-offs here. Files attached to tasks show up too.'"
				/>
				<div v-else class="rounded-6 border border-outline-gray-2">
					<header class="flex items-center justify-between border-b border-outline-gray-2 px-4 py-2.5 text-sm text-ink-gray-5">
						<span>{{ files.length }} {{ files.length === 1 ? 'file' : 'files' }}</span>
						<span class="hidden sm:inline">Newest first</span>
					</header>
					<ul class="divide-y divide-outline-gray-1">
						<li v-for="file in files" :key="file.name" :class="['flex items-center gap-3 px-4 py-2.5', viewing === file.name && 'bg-surface-gray-2']">
							<Icon :icon="fileIcon(file.file_name)" class="size-4 shrink-0 text-ink-gray-5" />
							<span class="min-w-0 flex-1">
								<button type="button" class="block max-w-full truncate text-left text-base-medium text-ink-gray-9 hover:underline" @click="viewing = file.name">
									{{ file.file_name }}
								</button>
								<span class="flex min-w-0 items-center gap-1 text-sm text-ink-gray-5">
									<Icon :icon="SOURCE_ICONS[file.source]" class="size-3.5 shrink-0" />
									<button v-if="file.task" type="button" class="truncate hover:text-ink-gray-8 hover:underline" @click="openTask(file.task)">
										{{ file.source === 'send_back' ? 'Send-back on ' : '' }}{{ file.source_label }}
									</button>
									<router-link v-else-if="file.page" :to="{ query: { tab: 'knowledge', page: file.page } }" class="truncate hover:text-ink-gray-8 hover:underline">
										{{ file.source_label }}
									</router-link>
									<span v-else class="truncate">Project</span>
									<span class="hidden shrink-0 sm:inline">· {{ file.uploaded_by?.full_name || file.owner }} · {{ timeAgo(file.creation) }}</span>
								</span>
							</span>
							<span class="hidden shrink-0 text-sm tabular-nums text-ink-gray-5 md:inline">{{ formatSize(file.file_size) }}</span>
							<a
								:href="file.file_url"
								:download="file.file_name"
								class="flex size-7 shrink-0 items-center justify-center rounded-5 text-ink-gray-6 hover:bg-surface-gray-2 hover:text-ink-gray-9"
								:aria-label="`Download ${file.file_name}`"
								title="Download"
							>
								<Icon icon="lucide-download" class="size-4" />
							</a>
							<Dropdown :options="categoryMenu(file)">
								<Button
									:variant="file.ob_doc_category ? 'subtle' : 'ghost'"
									:label="file.ob_doc_category || 'File as…'"
									icon-right="lucide-chevron-down"
									:loading="saving === file.name"
									:aria-label="`Category of ${file.file_name}`"
								/>
							</Dropdown>
						</li>
					</ul>
				</div>
			</div>
		</div>
		<FileViewer v-model="viewing" :files="files" />
	</div>
</template>

<script setup>
import { computed, ref } from 'vue'
import { Button, Dropdown, FileUploader, Icon, TabButtons, TextInput } from 'frappe-ui'
import FileViewer from '@/components/project/FileViewer.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import ErrorState from '@/components/ui/ErrorState.vue'
import Picker from '@/components/ui/Picker.vue'
import SkeletonList from '@/components/ui/SkeletonList.vue'
import ToggleChip from '@/components/ui/ToggleChip.vue'
import { call } from '@/api'
import { useQuery } from '@/composables/useQuery'
import { useTaskDrawer } from '@/composables/useTaskDrawer'
import { timeAgo } from '@/design/dates'
import { fileIcon, formatSize } from '@/design/files'
import { onChange } from '@/realtime'
import { showToast } from '@/utils/toast'

// Matches CATEGORIES in ob_projects/api/project_docs.py.
const CATEGORIES = ['SoW', 'Spec', 'Design', 'Sign-off', 'Meeting notes', 'Other']
const CATEGORY_OPTIONS = CATEGORIES.map((value) => ({ label: value, value }))
const UNFILED = '__unfiled'
const SOURCES = [
	{ label: 'All', value: 'all' },
	{ label: 'Project', value: 'project' },
	{ label: 'Tasks', value: 'task' },
	{ label: 'Pages', value: 'page' },
	{ label: 'Send-backs', value: 'send_back' },
]
const SOURCE_ICONS = { project: 'lucide-folder', task: 'lucide-square-check', page: 'lucide-book-open', send_back: 'lucide-rotate-ccw' }

const props = defineProps({ project: { type: String, required: true } })

const { openTask } = useTaskDrawer()
const docs = useQuery('ob_projects.api.project_docs.get_project_docs', () => ({ project: props.project }))
onChange('task', docs.reload)

const search = ref('')
const category = ref(null)
const source = ref('all')
const showVoice = ref(false)
const uploadAs = ref(null)
const saving = ref(null)
// The file open in the viewer beside the list; it steps through the list as filtered.
const viewing = ref(null)

const categoryOptions = computed(() => [{ label: 'Not filed yet', value: UNFILED }, ...CATEGORY_OPTIONS])
const voiceCount = computed(() => (docs.data?.files || []).filter((file) => file.is_voice_note).length)
const files = computed(() => {
	const words = search.value.trim().toLowerCase()
	return (docs.data?.files || []).filter(
		(file) =>
			(showVoice.value || !file.is_voice_note) &&
			(source.value === 'all' || file.source === source.value) &&
			(!category.value || (category.value === UNFILED ? !file.ob_doc_category : file.ob_doc_category === category.value)) &&
			(!words || `${file.file_name} ${file.source_label}`.toLowerCase().includes(words)),
	)
})

function categoryMenu(file) {
	return [
		...CATEGORIES.map((value) => ({ label: value, icon: file.ob_doc_category === value ? 'lucide-check' : null, onClick: () => fileAs(file, value) })),
		...(file.ob_doc_category ? [{ label: 'Clear', icon: 'lucide-x', onClick: () => fileAs(file, null) }] : []),
	]
}

async function fileAs(file, value) {
	saving.value = file.name
	try {
		await call('ob_projects.api.project_docs.set_doc_category', { project: props.project, file: file.name, category: value })
		docs.setData((data) => ({ ...data, files: data.files.map((row) => (row.name === file.name ? { ...row, ob_doc_category: value } : row)) }))
	} catch (error) {
		showToast({ title: "Couldn't file it", text: error.message, icon: 'lucide-x', iconClasses: 'text-ink-red-7' })
	} finally {
		saving.value = null
	}
}

async function onUploaded(file) {
	if (uploadAs.value && file?.name) {
		await call('ob_projects.api.project_docs.set_doc_category', { project: props.project, file: file.name, category: uploadAs.value }).catch(() => null)
	}
	showToast({ title: 'Uploaded', text: file?.file_name, icon: 'lucide-check' })
	docs.reload()
}

function onFailed(error) {
	showToast({ title: "Couldn't upload the file", text: error?.message || String(error || ''), icon: 'lucide-x', iconClasses: 'text-ink-red-7' })
}
</script>
