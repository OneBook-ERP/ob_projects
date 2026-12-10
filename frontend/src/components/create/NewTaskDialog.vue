<template>
	<Dialog v-model="state.open" title="New task" size="2xl">
		<template #default>
			<form class="flex flex-col gap-4" @submit.prevent>
				<FormControl v-model="form.subject" label="Task" placeholder="What needs doing?" autofocus />
				<div class="grid gap-4 sm:grid-cols-2">
					<Picker v-model="form.project" label="Project" :options="projectOptions(state.defaults.customer)" placeholder="Pick a project" />
					<PeoplePicker v-model="form.assignees" label="Assignees" placeholder="Unassigned" />
					<Picker v-model="form.priority" label="Priority" :options="meta.priorities" placeholder="Low" />
					<Picker v-model="form.task_size" label="Size" :options="sizeOptions()" placeholder="Not sized" />
					<Picker v-model="form.task_type" label="Type" :options="meta.task_types" placeholder="Any type" />
					<Picker v-model="form.ob_work_nature" label="Nature of work" :options="natureOptions()" placeholder="Not set" />
					<Picker v-model="form.ob_module" label="Module" :options="moduleOptions()" placeholder="No module" />
					<Picker
						v-if="repositories.length > 1"
						v-model="form.ob_repository"
						label="Repository"
						:options="repositories.map((name) => ({ label: name, value: name }))"
						placeholder="Where the code goes"
					/>
					<Picker v-model="form.ob_team" label="Team" :options="teamOptions()" placeholder="From the project" />
					<DatePicker v-model="form.exp_end_date" label="Due date" placeholder="No due date" />
				</div>
				<RichTextEditor v-model="form.description" :upload-to="{}" label="Description" placeholder="Context, acceptance criteria, links" />
				<div>
					<p class="mb-1.5 text-xs text-ink-gray-5">Voice note (optional) — say it instead of typing it</p>
					<VoiceRecorder v-if="state.open" v-model="voiceNote" />
				</div>

				<fieldset class="flex flex-col gap-2">
					<legend class="mb-1.5 text-xs text-ink-gray-5">Checklist</legend>
					<div v-for="(item, index) in form.checklist" :key="index" class="flex items-center gap-2">
						<Icon icon="lucide-square-check" class="size-4 text-ink-gray-4" />
						<TextInput v-model="form.checklist[index]" class="flex-1" :aria-label="`Checklist item ${index + 1}`" />
						<Button variant="ghost" icon="lucide-x" :label="`Remove checklist item ${index + 1}`" @click="form.checklist.splice(index, 1)" />
					</div>
					<TextInput v-model="nextItem" placeholder="Add a checklist item and press Enter" aria-label="New checklist item" @keydown.enter.prevent="addItem" />
				</fieldset>
			</form>
		</template>
		<template #actions="{ close }">
			<div class="flex items-center justify-end gap-2">
				<p v-if="!form.project && form.subject" class="mr-auto text-xs text-ink-gray-5">Pick a project to create the task.</p>
				<Button label="Cancel" @click="close" />
				<Button variant="solid" label="Create task" :disabled="!valid" :loading="saving" @click="submit" />
			</div>
		</template>
	</Dialog>
</template>

<script setup>
import { computed, reactive, ref, watch } from 'vue'
import { showToast } from '@/utils/toast'
import { Button, DatePicker, Dialog, FormControl, Icon, TextInput, upload } from 'frappe-ui'
import PeoplePicker from '@/components/ui/PeoplePicker.vue'
import Picker from '@/components/ui/Picker.vue'
import RichTextEditor from '@/components/ui/RichTextEditor.vue'
import VoiceRecorder from '@/components/task/VoiceRecorder.vue'
import { call } from '@/api'
import { emitChange } from '@/realtime'
import { createState } from '@/composables/useCreate'
import { useTaskDrawer } from '@/composables/useTaskDrawer'
import { moduleOptions, natureOptions, projectOptions, sizeOptions, useMeta } from '@/stores/meta'
import { teamOptions, useTeams } from '@/stores/teams'

const state = createState.task
const meta = useMeta()
const teams = useTeams()
const { openTask } = useTaskDrawer()

const saving = ref(false)
const nextItem = ref('')
const voiceNote = ref(null)
const form = reactive(blankForm())

function blankForm(defaults = {}) {
	return {
		subject: defaults.subject || '',
		project: defaults.project || null,
		assignees: defaults.assignee ? [defaults.assignee] : [],
		priority: defaults.priority || null,
		task_size: defaults.task_size || null,
		task_type: defaults.task_type || null,
		ob_work_nature: defaults.ob_work_nature || null,
		ob_module: defaults.ob_module || null,
		ob_repository: null,
		ob_team: defaults.ob_team || teams.current || null,
		exp_end_date: defaults.exp_end_date || '',
		description: '',
		checklist: [],
	}
}

watch(
	() => state.open,
	(open) => {
		if (!open) return
		Object.assign(form, blankForm(state.defaults))
		nextItem.value = ''
		voiceNote.value = null
	},
)

// The project's repositories: with more than one, development work says which it is
// for (that is where its GitHub issue opens); with one, the server fills it in.
const repositories = ref([])
watch(
	() => form.project,
	async (project) => {
		repositories.value = []
		form.ob_repository = null
		if (!project) return
		const names = await call('ob_projects.api.github.project_repository_options', { project }).catch(() => [])
		if (form.project === project) repositories.value = names
	},
)

const valid = computed(() => form.subject.trim() && form.project)

function addItem() {
	if (nextItem.value.trim()) form.checklist.push(nextItem.value.trim())
	nextItem.value = ''
}

// The task exists by now, so a failed upload must not lose it: say so and move on.
async function attachVoiceNote(card) {
	if (!voiceNote.value) return
	try {
		await upload(voiceNote.value, { private: true, doctype: 'Task', docname: card.name })
		card.voice_note_count = (card.voice_note_count || 0) + 1
	} catch (error) {
		showToast({ title: 'Task created, but the voice note did not save', text: error?.message || '', icon: 'lucide-x', iconClasses: 'text-ink-red-7' })
	}
}

async function submit() {
	if (!valid.value || saving.value) return
	addItem()
	saving.value = true
	try {
		const card = await call('ob_projects.api.tasks.quick_add_task', {
			subject: form.subject,
			project: form.project,
			assignees: form.assignees,
			priority: form.priority,
			task_size: form.task_size,
			task_type: form.task_type,
			ob_work_nature: form.ob_work_nature,
			ob_module: form.ob_module,
			ob_repository: form.ob_repository,
			ob_team: form.ob_team,
			exp_end_date: form.exp_end_date || null,
			description: form.description.replace(/<p><\/p>/g, '').trim() || null,
			checklist: form.checklist,
		})
		await attachVoiceNote(card)
		state.open = false
		emitChange('task', card.name)
		showToast({ title: 'Task created', text: card.subject, icon: 'lucide-check' })
		if (state.onCreated) state.onCreated(card)
		else openTask(card.name)
	} catch (error) {
		showToast({ title: "Couldn't create the task", text: error.message, icon: 'lucide-x', iconClasses: 'text-ink-red-7' })
	} finally {
		saving.value = false
	}
}
</script>
