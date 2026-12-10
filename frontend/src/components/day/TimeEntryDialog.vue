<template>
	<Dialog v-model="open" :title="entry ? 'Edit this time' : 'Log time'" size="lg">
		<template #default>
			<form class="flex flex-col gap-4" @submit.prevent>
				<Picker
					v-if="!block"
					v-model="task"
					label="Task (optional)"
					:options="taskOptions"
					placeholder="Not against a task"
				/>
				<p v-else-if="block.task" class="text-base text-ink-gray-8">{{ block.subject || block.task }}</p>
				<template v-if="!chosenTask">
					<FormControl v-model="title" label="What you did" placeholder="e.g. Standup, interview, support call" autofocus />
					<Picker v-model="project" label="Project (optional)" :options="projectOptions()" placeholder="No project" />
				</template>
				<div :class="['grid gap-3', chosenTask ? 'sm:grid-cols-2' : 'sm:grid-cols-3']">
					<!-- A task's time is logged as the activity its type maps to. -->
					<FormControl
						v-if="!chosenTask"
						type="select"
						label="Activity"
						:model-value="activityType"
						:options="activityOptions"
						@update:model-value="(value) => (activityType = value)"
					/>
					<!-- Every quarter hour of the day is far too long a list for a
					select, which renders it at full height: use the searchable picker,
					as the Team slot dialog does. -->
					<Picker
						label="From"
						:model-value="startMin"
						:options="START_OPTIONS"
						@update:model-value="(value) => (startMin = Number(value))"
					/>
					<FormControl
						type="select"
						label="For"
						:model-value="durationMin"
						:options="DURATION_OPTIONS"
						@update:model-value="(value) => (durationMin = Number(value))"
					/>
				</div>
				<p class="text-sm text-ink-gray-5">
					{{ clockLabel(startMin) }}–{{ clockLabel(startMin + durationMin) }} on {{ formatDate(date) }}. This goes on
					your timesheet, {{ chosenTask ? 'against the task' : 'against the project if you pick one' }}.
				</p>
			</form>
		</template>
		<template #actions>
			<div class="flex items-center justify-end gap-2">
				<Button v-if="entry" variant="ghost" label="Remove" :loading="removing" @click="remove" />
				<Button label="Cancel" @click="open = false" />
				<Button variant="solid" :label="entry ? 'Save' : 'Log it'" :disabled="!chosenTask && !title.trim()" :loading="saving" @click="submit" />
			</div>
		</template>
	</Dialog>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { Button, Dialog, FormControl } from 'frappe-ui'
import { call } from '@/api'
import { showToast } from '@/utils/toast'
import Picker from '@/components/ui/Picker.vue'
import { formatDate, parseDate, toISODateTime } from '@/design/dates'
import { atMinutes, clockLabel, formatDuration, minutesOfDay } from '@/design/schedule'
import { projectOptions, useMeta } from '@/stores/meta'

const START_OPTIONS = Array.from({ length: (22 - 6) * 4 }, (_, step) => 6 * 60 + step * 15).map((minutes) => ({
	label: clockLabel(minutes),
	value: minutes,
}))
const DURATION_OPTIONS = [15, 30, 45, 60, 90, 120, 180, 240].map((minutes) => ({
	label: formatDuration(minutes),
	value: minutes,
}))

const props = defineProps({
	// The entry being edited, or null when logging new time.
	block: { type: Object, default: null },
	date: { type: String, required: true },
	activityTypes: { type: Array, default: () => [] },
	defaultActivityType: { type: String, default: null },
	// Where new time starts: the end of the day's last block, so logging one
	// stretch after another needs no picking.
	suggestedStart: { type: Number, default: 9 * 60 },
})
const emit = defineEmits(['saved'])
const open = defineModel('open', { type: Boolean, default: false })

useMeta()

const task = ref(null)
const tasks = ref([])
const title = ref('')
const project = ref(null)
const activityType = ref(null)
const startMin = ref(9 * 60)
const durationMin = ref(30)
const saving = ref(false)
const removing = ref(false)

const taskOptions = computed(() =>
	tasks.value.map((row) => ({ label: row.project_name ? `${row.subject} · ${row.project_name}` : row.subject, value: row.name })),
)
const chosenTask = computed(() => (props.block ? props.block.task : task.value))

const activityOptions = computed(() => props.activityTypes.map((name) => ({ label: name, value: name })))

watch(open, (isOpen) => {
	if (!isOpen) return
	const block = props.block
	task.value = null
	if (!block) loadTasks()
	title.value = block?.title || ''
	project.value = block?.project || null
	activityType.value = block?.activity_type || props.defaultActivityType
	startMin.value = block ? minutesOfDay(parseDate(block.from_time)) : props.suggestedStart
	durationMin.value = block ? Math.max(15, Math.round((parseDate(block.to_time) - parseDate(block.from_time)) / 60000)) : 30
})

async function loadTasks() {
	try {
		tasks.value = await call('ob_projects.api.blocks.loggable_tasks')
	} catch {
		tasks.value = []
	}
}

async function submit() {
	saving.value = true
	try {
		const slot = {
			title: title.value.trim(),
			project: project.value,
			activity_type: activityType.value,
			from_time: toISODateTime(atMinutes(props.date, startMin.value)),
			to_time: toISODateTime(atMinutes(props.date, startMin.value + durationMin.value)),
		}
		if (!props.block && task.value) {
			await call('ob_projects.api.blocks.create_block', { task: task.value, from_time: slot.from_time, to_time: slot.to_time })
		} else if (props.block?.task) {
			await call('ob_projects.api.blocks.move_block', { name: props.block.name, from_time: slot.from_time, to_time: slot.to_time })
		} else if (props.block) {
			await call('ob_projects.api.blocks.move_block', {
				name: props.block.name,
				from_time: slot.from_time,
				to_time: slot.to_time,
			})
			await call('ob_projects.api.blocks.describe_block', {
				name: props.block.name,
				title: slot.title,
				project: slot.project,
				activity_type: slot.activity_type,
			})
		} else {
			await call('ob_projects.api.blocks.create_block', slot)
		}
		emit('saved')
		open.value = false
	} catch (error) {
		showToast({ title: "Couldn't save the time", text: error.message, icon: 'lucide-x', iconClasses: 'text-ink-red-7' })
	} finally {
		saving.value = false
	}
}

async function remove() {
	removing.value = true
	try {
		await call('ob_projects.api.blocks.delete_block', { name: props.block.name })
		emit('saved')
		open.value = false
	} catch (error) {
		showToast({ title: "Couldn't remove the time", text: error.message, icon: 'lucide-x', iconClasses: 'text-ink-red-7' })
	} finally {
		removing.value = false
	}
}
</script>
