<template>
	<Dialog v-model="open" title="Import tasks from Excel" size="3xl">
		<template #default>
			<div class="flex flex-col gap-4">
				<p class="text-base text-ink-gray-7">
					One row per task. Subject is the only column a row needs; the rest are optional. New tasks start at the
					beginning of the flow, assigned if the row names someone. A subject already on this project is skipped, so
					uploading the same sheet twice makes no doubles.
				</p>
				<div class="flex flex-wrap items-center gap-2">
					<Button icon-left="lucide-upload" :label="fileName || 'Choose a sheet'" :loading="reading" @click="input?.click()" />
					<Button variant="ghost" icon-left="lucide-file-down" label="Download the template" @click="downloadTemplate(project)" />
					<input ref="input" type="file" class="hidden" accept=".xlsx" @change="onPick" />
				</div>

				<template v-if="rows.length">
					<p class="text-sm text-ink-gray-6">
						{{ counts.ready }} to create<template v-if="counts.skipped"> · {{ counts.skipped }} already here</template><template v-if="counts.invalid"> · {{ counts.invalid }} with problems, left out</template>
					</p>
					<div class="max-h-96 overflow-auto rounded-6 border border-outline-gray-2">
						<table class="w-full text-left text-sm">
							<thead class="sticky top-0 bg-surface-gray-1 text-ink-gray-5">
								<tr>
									<th class="w-14 px-3 py-2 font-medium">Row</th>
									<th class="px-3 py-2 font-medium">Subject</th>
									<th class="px-3 py-2 font-medium">Result</th>
								</tr>
							</thead>
							<tbody class="divide-y divide-outline-gray-1">
								<tr v-for="row in rows" :key="row.row">
									<td class="px-3 py-2 tabular-nums text-ink-gray-5">{{ row.row }}</td>
									<td class="px-3 py-2 text-ink-gray-8">{{ row.subject || '—' }}</td>
									<td class="px-3 py-2">
										<span v-if="row.state === 'ready'" class="text-ink-green-6">Will be created</span>
										<span v-else-if="row.state === 'skipped'" class="text-ink-gray-5">{{ row.note }}</span>
										<span v-else class="text-ink-red-6">{{ row.errors.join('; ') }}</span>
									</td>
								</tr>
							</tbody>
						</table>
					</div>
				</template>
			</div>
		</template>
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button label="Cancel" @click="open = false" />
				<Button
					variant="solid"
					:label="counts.ready ? `Create ${counts.ready} ${counts.ready === 1 ? 'task' : 'tasks'}` : 'Create tasks'"
					:disabled="!counts.ready"
					:loading="importing"
					@click="runImport"
				/>
			</div>
		</template>
	</Dialog>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { Button, Dialog, upload } from 'frappe-ui'
import { call } from '@/api'
import { downloadTemplate } from '@/design/taskSheet'
import { showToast } from '@/utils/toast'

const props = defineProps({ project: { type: String, required: true } })
const emit = defineEmits(['imported'])
const open = defineModel('open', { type: Boolean, default: false })

const input = ref(null)
const fileName = ref('')
const fileUrl = ref(null)
const rows = ref([])
const reading = ref(false)
const importing = ref(false)

const counts = computed(() => ({
	ready: rows.value.filter((row) => row.state === 'ready').length,
	skipped: rows.value.filter((row) => row.state === 'skipped').length,
	invalid: rows.value.filter((row) => row.state === 'invalid').length,
}))

watch(open, (isOpen) => {
	if (!isOpen) return
	fileName.value = ''
	fileUrl.value = null
	rows.value = []
})

async function onPick(event) {
	const file = event.target.files?.[0]
	event.target.value = ''
	if (!file) return
	reading.value = true
	rows.value = []
	try {
		// Uploaded attached to nothing, read here and removed once the import runs.
		const uploaded = await upload(file, { private: true })
		fileName.value = file.name
		fileUrl.value = uploaded.file_url
		rows.value = (await call('ob_projects.api.task_sheet.preview_import', { project: props.project, file_url: uploaded.file_url })).rows
	} catch (error) {
		showToast({ title: "Couldn't read the sheet", text: error.message, icon: 'lucide-x', iconClasses: 'text-ink-red-7' })
	} finally {
		reading.value = false
	}
}

async function runImport() {
	importing.value = true
	try {
		const result = await call('ob_projects.api.task_sheet.import_tasks', { project: props.project, file_url: fileUrl.value })
		const made = result.created.length
		showToast({
			title: `${made} ${made === 1 ? 'task' : 'tasks'} created`,
			text: result.skipped || result.invalid ? `${result.skipped} already here, ${result.invalid} left out` : undefined,
			icon: 'lucide-check',
		})
		emit('imported')
		open.value = false
	} catch (error) {
		showToast({ title: "Couldn't import the tasks", text: error.message, icon: 'lucide-x', iconClasses: 'text-ink-red-7' })
	} finally {
		importing.value = false
	}
}
</script>
