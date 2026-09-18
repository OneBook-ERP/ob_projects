<template>
	<Dialog v-model="open" :options="{ title: person ? `Assign work to ${person.full_name}` : 'Assign work', size: 'lg' }">
		<template #body-content>
			<div v-if="person" class="flex flex-col gap-4">
				<p class="text-sm text-ink-gray-6">{{ dayLabel }}</p>
				<div class="grid grid-cols-2 gap-3">
					<Picker v-model="startMin" label="From" :options="startOptions" />
					<Picker v-model="endMin" label="To" :options="endOptions" />
				</div>
				<p v-if="clashes.length" class="flex items-start gap-2 rounded-md bg-surface-amber-2 px-3 py-2 text-sm text-ink-amber-3" role="status">
					<Icon icon="triangle-alert" class="mt-0.5 size-4 shrink-0" />
					<span>Overlaps {{ clashes.map((block) => `“${block.task.subject}” (${clockLabel(block.startMin)}–${clockLabel(block.endMin)})`).join(', ') }}.</span>
				</p>

				<TabButtons v-model="mode" :buttons="[{ label: 'Existing task', value: 'existing' }, { label: 'New task', value: 'new' }]" />

				<Autocomplete v-if="mode === 'existing'" :options="taskGroups" :model-value="taskName" placeholder="Search tasks" @update:model-value="(option) => (taskName = option?.value ?? option ?? null)" />
				<template v-else>
					<FormControl v-model="subject" label="Task" placeholder="What needs doing?" />
					<div class="grid gap-3 sm:grid-cols-2">
						<Picker v-model="project" label="Project" :options="projectOptions()" placeholder="Pick a project" />
						<DatePicker v-model="dueDate" label="Due date" placeholder="No due date" />
					</div>
				</template>
			</div>
		</template>
		<template #actions="{ close }">
			<div class="flex justify-end gap-2">
				<Button label="Cancel" @click="close" />
				<Button variant="solid" :label="mode === 'new' ? 'Create and assign' : 'Assign'" :disabled="!valid" :loading="saving" @click="submit" />
			</div>
		</template>
	</Dialog>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { showToast } from '@/utils/toast'
import { Autocomplete, Button, DatePicker, Dialog, FormControl, TabButtons } from 'frappe-ui'
import Icon from '@/components/Icon.vue'
import Picker from '@/components/ui/Picker.vue'
import { call } from '@/api'
import { emitChange } from '@/realtime'
import { formatDate, toISODateTime } from '@/design/dates'
import { atMinutes, clockLabel, sizeDuration, timeOptions } from '@/design/schedule'
import { projectOptions, useMeta } from '@/stores/meta'

const props = defineProps({
	person: { type: Object, default: null },
	date: { type: String, required: true },
	slot: { type: Object, default: null },
	workday: { type: Object, required: true },
	backlog: { type: Object, required: true },
})
const open = defineModel('open', { type: Boolean, default: false })

useMeta()
const mode = ref('existing')
const startMin = ref(null)
const endMin = ref(null)
const taskName = ref(null)
const subject = ref('')
const project = ref(null)
const dueDate = ref('')
const saving = ref(false)
// How long the slot stays when the start time moves: the picked task's size.
let duration = 60

watch(open, (isOpen) => {
	if (!isOpen || !props.slot) return
	startMin.value = props.slot.startMin
	endMin.value = Math.min(props.slot.endMin, props.slot.startMin + 60)
	duration = 60
	mode.value = 'existing'
	taskName.value = null
	subject.value = ''
	project.value = null
	dueDate.value = ''
})

const startOptions = computed(() => timeOptions(props.workday.start_hour - 1, props.workday.end_hour))
const endOptions = computed(() => timeOptions(props.workday.start_hour - 1, props.workday.end_hour + 1).filter((option) => option.value > startMin.value))
const dayLabel = computed(() => formatDate(props.date, { weekday: 'long', day: 'numeric', month: 'long' }))

// Picking a task fits the slot to its size.
watch(taskName, (name) => {
	const task = [...props.backlog.unscheduled, ...props.backlog.unassigned].find((row) => row.name === name)
	if (!task) return
	duration = sizeDuration(task)
	endMin.value = startMin.value + duration
})

watch(startMin, (value) => {
	if (endMin.value <= value) endMin.value = value + duration
})

// A hand-picked end time wins over the size until another task is chosen.
watch(endMin, (value) => {
	if (value > startMin.value) duration = value - startMin.value
})

const clashes = computed(() =>
	(props.person?.blocks || []).filter((block) => block.startMin < endMin.value && block.endMin > startMin.value && block.task.name !== taskName.value),
)

const taskGroups = computed(() => {
	const option = (task) => ({ label: task.subject, value: task.name, description: task.customer_short_name || task.project_name })
	const mine = props.backlog.unscheduled.filter((task) => task.assignees?.some((a) => a.user === props.person?.user))
	const others = props.backlog.unscheduled.filter((task) => !mine.includes(task))
	return [
		{ group: `${props.person?.full_name || 'Their'} · not scheduled`, items: mine.map(option) },
		{ group: 'Unassigned', items: props.backlog.unassigned.map(option) },
		{ group: 'Assigned to others · not scheduled', items: others.map(option) },
	].filter((group) => group.items.length)
})

const valid = computed(() => endMin.value > startMin.value && (mode.value === 'existing' ? taskName.value : subject.value.trim() && project.value))

async function submit() {
	if (!valid.value || saving.value) return
	saving.value = true
	const start = atMinutes(props.date, startMin.value)
	const end = atMinutes(props.date, endMin.value)
	const slot = { planned_start: toISODateTime(start), planned_end: toISODateTime(end) }
	try {
		const card =
			mode.value === 'existing'
				? await call('ob_projects.api.blocks.create_block', {
						task: taskName.value,
						user: props.person.user,
						from_time: slot.planned_start,
						to_time: slot.planned_end,
					})
				: await call('ob_projects.api.tasks.quick_add_task', {
						subject: subject.value,
						project: project.value,
						assignee: props.person.user,
						exp_end_date: dueDate.value || null,
						...slot,
					})
		open.value = false
		emitChange('task', card.task || card.name)
		showToast({
			title: `${props.person.full_name} · ${clockLabel(startMin.value)}–${clockLabel(endMin.value)}`,
			text: card.subject || card.title,
			icon: 'check',
		})
	} catch (error) {
		showToast({ title: "Couldn't assign the work", text: error.message, icon: 'x', iconClasses: 'text-ink-red-4' })
	} finally {
		saving.value = false
	}
}
</script>
