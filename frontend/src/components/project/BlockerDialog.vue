<template>
	<Dialog v-model="open" :title="blocker ? 'Edit blocker' : 'Raise a blocker'" size="lg">
		<template #default>
			<form class="flex flex-col gap-4" @submit.prevent>
				<FormControl v-model="form.title" label="What is holding it up" placeholder="Waiting for the client's GST portal login" :disabled="saving" />
				<FormControl v-model="form.details" type="textarea" label="Details" placeholder="Asked on Monday, chased Wednesday…" :disabled="saving" />
				<div class="grid gap-4 sm:grid-cols-2">
					<Picker v-model="form.waiting_on" label="Waiting on" :options="WAITING_ON" :disabled="saving" />
					<Picker v-model="form.assigned_to" label="Who is chasing it" :options="userOptions()" placeholder="Nobody yet" :disabled="saving" />
				</div>
				<Picker v-model="form.task" label="Task it holds up" :options="taskOptions" placeholder="The whole project" :disabled="saving" />
			</form>
		</template>
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button label="Cancel" :disabled="saving" @click="open = false" />
				<Button variant="solid" :label="blocker ? 'Save' : 'Raise blocker'" :loading="saving" :disabled="!form.title.trim()" @click="save" />
			</div>
		</template>
	</Dialog>
</template>

<script setup>
import { computed, reactive, ref, watch } from 'vue'
import { Button, Dialog, FormControl } from 'frappe-ui'
import Picker from '@/components/ui/Picker.vue'
import { call } from '@/api'
import { userOptions } from '@/stores/meta'
import { showToast } from '@/utils/toast'

const WAITING_ON = ['Us', 'Client', 'Third party'].map((value) => ({ label: value, value }))

const props = defineProps({
	modelValue: { type: Boolean, default: false },
	project: { type: String, required: true },
	// The blocker being edited, or nothing to raise a new one.
	blocker: { type: Object, default: null },
	tasks: { type: Array, default: () => [] },
})
const emit = defineEmits(['update:modelValue', 'saved'])

const open = ref(props.modelValue)
const saving = ref(false)
const form = reactive({ title: '', details: '', waiting_on: 'Us', assigned_to: null, task: null })

const taskOptions = computed(() => props.tasks.map((task) => ({ label: task.subject, value: task.name })))

watch(
	() => props.modelValue,
	(value) => (open.value = value),
)
watch(open, (value) => {
	emit('update:modelValue', value)
	if (value) fill()
})

function fill() {
	const blocker = props.blocker || {}
	Object.assign(form, {
		title: blocker.title || '',
		details: blocker.details || '',
		waiting_on: blocker.waiting_on || 'Us',
		assigned_to: blocker.assigned_to || null,
		task: blocker.task || null,
	})
}

async function save() {
	saving.value = true
	try {
		const rows = await call('ob_projects.api.project_overview.save_blocker', {
			project: props.project,
			name: props.blocker?.name,
			...form,
		})
		emit('saved', rows)
		open.value = false
	} catch (error) {
		showToast({ title: "Couldn't save the blocker", text: error.message, icon: 'lucide-x', iconClasses: 'text-ink-red-7' })
	} finally {
		saving.value = false
	}
}
</script>
