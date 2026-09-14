<template>
	<Dialog v-model="state.open" :options="{ title: 'New task', size: 'xl' }">
		<template #body-content>
			<form class="flex flex-col gap-4" @submit.prevent="submit">
				<FormControl v-model="form.subject" label="Task" placeholder="What needs doing?" autofocus />
				<div class="grid gap-4 sm:grid-cols-2">
					<Picker v-model="form.project" label="Project" :options="projectOptions(state.defaults.customer)" placeholder="Pick a project" />
					<Picker v-model="form.assignee" label="Assignee" :options="userOptions()" placeholder="Unassigned" />
					<Picker v-model="form.task_type" label="Type" :options="meta.task_types" placeholder="Any type" />
					<DatePicker v-model="form.exp_end_date" label="Due date" placeholder="No due date" />
				</div>
				<FormControl v-model="form.description" type="textarea" label="Description" :rows="4" placeholder="Context, acceptance criteria, links" />

				<fieldset class="flex flex-col gap-2">
					<legend class="mb-1.5 text-xs text-ink-gray-5">Checklist</legend>
					<div v-for="(item, index) in form.checklist" :key="index" class="flex items-center gap-2">
						<Icon icon="square-check" class="size-4 text-ink-gray-4" />
						<TextInput v-model="form.checklist[index]" class="flex-1" :aria-label="`Checklist item ${index + 1}`" />
						<Button variant="ghost" icon="x" :aria-label="`Remove checklist item ${index + 1}`" @click="form.checklist.splice(index, 1)" />
					</div>
					<TextInput
						v-model="nextItem"
						placeholder="Add a checklist item and press Enter"
						aria-label="New checklist item"
						@keydown.enter.prevent="addItem"
					/>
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
import { Button, DatePicker, Dialog, FormControl, TextInput, toast } from 'frappe-ui'
import Icon from '@/components/Icon.vue'
import Picker from '@/components/ui/Picker.vue'
import { call } from '@/api'
import { emitChange } from '@/realtime'
import { createState } from '@/composables/useCreate'
import { useTaskDrawer } from '@/composables/useTaskDrawer'
import { projectOptions, useMeta, userOptions } from '@/stores/meta'

const state = createState.task
const meta = useMeta()
const { openTask } = useTaskDrawer()

const saving = ref(false)
const nextItem = ref('')
const form = reactive(blankForm())

function blankForm(defaults = {}) {
	return {
		subject: '',
		project: defaults.project || null,
		assignee: defaults.assignee || null,
		task_type: defaults.task_type || null,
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
	},
)

const valid = computed(() => form.subject.trim() && form.project)

function addItem() {
	if (nextItem.value.trim()) form.checklist.push(nextItem.value.trim())
	nextItem.value = ''
}

async function submit() {
	if (!valid.value || saving.value) return
	addItem()
	saving.value = true
	try {
		const card = await call('ob_projects.api.tasks.quick_add_task', {
			subject: form.subject,
			project: form.project,
			assignee: form.assignee,
			task_type: form.task_type,
			exp_end_date: form.exp_end_date || null,
			description: toHtml(form.description),
			checklist: form.checklist,
		})
		state.open = false
		emitChange('task', card.name)
		toast({ title: 'Task created', text: card.subject, icon: 'check' })
		openTask(card.name)
	} catch (error) {
		toast({ title: "Couldn't create the task", text: error.message, icon: 'x', iconClasses: 'text-ink-red-4' })
	} finally {
		saving.value = false
	}
}

function toHtml(text) {
	if (!text.trim()) return null
	const escape = (value) => value.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
	return text
		.trim()
		.split(/\n{2,}/)
		.map((paragraph) => `<p>${escape(paragraph).replace(/\n/g, '<br>')}</p>`)
		.join('')
}
</script>
