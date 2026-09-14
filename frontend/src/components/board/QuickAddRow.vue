<template>
	<button
		v-if="!open"
		type="button"
		class="flex w-full items-center gap-1.5 rounded-md px-2 py-1.5 text-sm text-ink-gray-5 transition-colors hover:bg-surface-gray-2 hover:text-ink-gray-8 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
		@click="expand"
	>
		<Icon icon="plus" class="size-4" />
		Add task
	</button>
	<form
		v-else
		ref="formRef"
		class="flex flex-col gap-2 rounded-md border border-outline-gray-3 bg-surface-white p-2 shadow-sm"
		@submit.prevent
		@keydown.enter.prevent="submit({ keepOpen: $event.shiftKey })"
		@keydown.esc.prevent="collapse"
	>
		<TextInput v-model="subject" placeholder="What needs doing?" aria-label="Task name" />
		<Picker v-if="!defaults.project" v-model="project" :options="projectOptions(defaults.customer)" placeholder="Project" />
		<PeoplePicker v-model="assignees" placeholder="Assignees" />
		<div class="grid grid-cols-2 gap-2">
			<Picker v-model="taskSize" :options="sizeOptions()" placeholder="Size" />
			<DatePicker v-model="dueDate" placeholder="Due date" />
		</div>
		<div class="flex items-center gap-2">
			<Button variant="solid" label="Add" :loading="saving" :disabled="!canSubmit" @click="submit({ keepOpen: false })" />
			<Button variant="ghost" label="Cancel" @click="collapse" />
			<span class="ml-auto hidden text-[11px] text-ink-gray-4 sm:inline">Shift+Enter adds another</span>
		</div>
	</form>
</template>

<script setup>
import { computed, nextTick, ref } from 'vue'
import { showToast } from '@/utils/toast'
import { Button, DatePicker, TextInput } from 'frappe-ui'
import Icon from '@/components/Icon.vue'
import PeoplePicker from '@/components/ui/PeoplePicker.vue'
import Picker from '@/components/ui/Picker.vue'
import { call } from '@/api'
import { emitChange } from '@/realtime'
import { projectOptions, sizeOptions, useMeta } from '@/stores/meta'

const LAST_PROJECT_KEY = 'ob-projects-last-project'

const props = defineProps({
	// Field values a task added here starts with, e.g. { project }, { assignee } or { priority }.
	defaults: { type: Object, default: () => ({}) },
})
const emit = defineEmits(['created'])

const meta = useMeta()
const open = ref(false)
const saving = ref(false)
const formRef = ref(null)
const subject = ref('')
const project = ref(null)
const assignees = ref([])
const taskSize = ref(null)
const dueDate = ref('')

const canSubmit = computed(() => subject.value.trim() && (props.defaults.project || project.value))

async function expand() {
	open.value = true
	project.value = props.defaults.project || rememberedProject()
	assignees.value = props.defaults.assignee ? [props.defaults.assignee] : []
	taskSize.value = props.defaults.task_size || null
	dueDate.value = props.defaults.exp_end_date || ''
	await nextTick()
	formRef.value?.querySelector('input')?.focus()
}

function collapse() {
	open.value = false
	subject.value = ''
}

async function submit({ keepOpen }) {
	if (!canSubmit.value || saving.value) return
	saving.value = true
	try {
		const card = await call('ob_projects.api.tasks.quick_add_task', {
			subject: subject.value,
			project: props.defaults.project || project.value,
			assignees: assignees.value,
			task_size: taskSize.value,
			priority: props.defaults.priority || null,
			exp_end_date: dueDate.value || null,
			task_type: props.defaults.task_type || null,
		})
		rememberProject(card.project)
		emitChange('task', card.name)
		emit('created', card)
		subject.value = ''
		if (keepOpen) {
			formRef.value?.querySelector('input')?.focus()
		} else {
			collapse()
			showToast({ title: 'Task added', text: card.subject, icon: 'check' })
		}
	} catch (error) {
		showToast({ title: "Couldn't add the task", text: error.message, icon: 'x', iconClasses: 'text-ink-red-4' })
	} finally {
		saving.value = false
	}
}

function rememberedProject() {
	try {
		const name = localStorage.getItem(LAST_PROJECT_KEY)
		const allowed = projectOptions(props.defaults.customer).some((option) => option.value === name)
		return allowed || !meta.loaded ? name : null
	} catch {
		return null
	}
}

function rememberProject(name) {
	try {
		localStorage.setItem(LAST_PROJECT_KEY, name)
	} catch {
		// Not remembered; the picker just starts empty next time.
	}
}
</script>
