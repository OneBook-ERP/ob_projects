<template>
	<div class="flex flex-col gap-6">
		<div v-if="detail.is_internal && task.bounce_count && task.last_rejection_reason" class="rounded-md bg-surface-red-1 px-3 py-2.5">
			<p class="text-sm font-medium text-ink-red-4">
				Sent back {{ task.bounce_count === 1 ? 'once' : `${task.bounce_count} times` }} — latest feedback
			</p>
			<p class="mt-1 whitespace-pre-line text-base text-ink-gray-8">{{ task.last_rejection_reason }}</p>
		</div>

		<dl class="grid grid-cols-[7.5rem_minmax(0,1fr)] items-center gap-x-3 gap-y-2.5 text-base">
			<dt class="text-ink-gray-5">Assignees</dt>
			<dd>
				<PeoplePicker v-if="editable" :model-value="assigneeUsers" placeholder="Unassigned" @update:model-value="assign" />
				<span v-else-if="task.assignees?.length" class="flex items-center gap-2 text-ink-gray-8">
					<AvatarStack :people="task.assignees" size="sm" />{{ task.assignees.map((person) => person.full_name).join(', ') }}
				</span>
				<span v-else class="text-ink-gray-4">Unassigned</span>
			</dd>

			<dt class="text-ink-gray-5">Project</dt>
			<dd>
				<Picker v-if="editable" :model-value="task.project" :options="projectOptions()" @update:model-value="(value) => save({ project: value })" />
				<span v-else class="text-ink-gray-8">{{ task.project_name || '—' }}</span>
			</dd>

			<template v-if="detail.is_internal">
				<dt class="text-ink-gray-5">Reviewer</dt>
				<dd class="text-ink-gray-8">{{ ownerName }}</dd>

				<dt class="text-ink-gray-5">Priority</dt>
				<dd>
					<Picker v-if="editable" :model-value="task.priority" :options="meta.priorities" placeholder="Low" @update:model-value="(value) => save({ priority: value })" />
					<Chip v-else :tone="priorityMeta(task.priority).tone" icon="flag" :label="task.priority || 'Low'" />
				</dd>
			</template>

			<dt class="text-ink-gray-5">Size</dt>
			<dd>
				<Picker v-if="editable" :model-value="task.task_size" :options="sizeOptions()" placeholder="Not sized" @update:model-value="(value) => save({ task_size: value })" />
				<span v-else class="text-ink-gray-8">{{ task.task_size ? sizeLabel(task.task_size) : '—' }}</span>
			</dd>

			<dt class="text-ink-gray-5">Type</dt>
			<dd>
				<Picker v-if="editable" :model-value="task.task_type" :options="meta.task_types" placeholder="No type" @update:model-value="(value) => save({ task_type: value })" />
				<span v-else class="text-ink-gray-8">{{ task.task_type || '—' }}</span>
			</dd>

			<dt class="text-ink-gray-5">Module</dt>
			<dd>
				<Picker v-if="editable" :model-value="task.ob_module" :options="moduleOptions()" placeholder="No module" @update:model-value="(value) => save({ ob_module: value })" />
				<span v-else class="text-ink-gray-8">{{ task.ob_module || '—' }}</span>
			</dd>

			<dt class="text-ink-gray-5">Due date</dt>
			<dd>
				<DatePicker v-if="editable" :model-value="dateOnly(task.exp_end_date)" placeholder="No due date" clearable @change="(value) => save({ exp_end_date: value || null })" />
				<span v-else class="text-ink-gray-8">{{ task.exp_end_date ? formatDate(task.exp_end_date, { day: 'numeric', month: 'long', year: 'numeric' }) : '—' }}</span>
			</dd>

			<template v-if="detail.is_internal">
				<dt class="text-ink-gray-5">Planned for</dt>
				<dd>
					<DatePicker v-if="editable" :model-value="task.planned_date || ''" placeholder="Not planned" clearable @change="(value) => save({ planned_date: value || null })" />
					<span v-else class="text-ink-gray-8">{{ task.planned_date ? formatDate(task.planned_date) : '—' }}</span>
				</dd>
			</template>

			<template v-if="detail.is_internal && task.planned_date">
				<dt class="text-ink-gray-5">Time</dt>
				<dd class="flex flex-wrap items-center gap-2">
					<template v-if="editable">
						<FormControl
							type="select"
							class="w-28"
							aria-label="Start time"
							:model-value="startMinutes ?? ''"
							:options="START_OPTIONS"
							@update:model-value="(value) => saveSlot({ startMin: value === '' || value === undefined ? null : Number(value) })"
						/>
						<FormControl
							v-if="startMinutes !== null"
							type="select"
							class="w-28"
							aria-label="How long it takes"
							:model-value="durationMinutes"
							:options="DURATION_OPTIONS"
							@update:model-value="(value) => saveSlot({ durationMin: Number(value) })"
						/>
						<Button v-if="startMinutes !== null" variant="ghost" icon="x" label="Clear the time" @click="saveSlot({ startMin: null })" />
					</template>
					<span v-else class="text-ink-gray-8">{{ slotLabel }}</span>
				</dd>
			</template>

			<template v-if="task.context_doctype && task.context_record">
				<dt class="text-ink-gray-5">Related record</dt>
				<dd>
					<a
						v-if="detail.context_record_visible"
						:href="deskLink"
						target="_blank"
						rel="noopener"
						class="inline-flex items-center gap-1 rounded bg-surface-gray-2 px-1.5 py-0.5 text-sm text-ink-gray-7 hover:bg-surface-gray-3"
					>
						{{ task.context_doctype }} · {{ task.context_record }}
						<Icon icon="external-link" class="size-3" />
					</a>
					<Tooltip v-else text="You don't have access to this record">
						<span class="inline-flex cursor-not-allowed items-center gap-1 rounded bg-surface-gray-1 px-1.5 py-0.5 text-sm text-ink-gray-4">
							{{ task.context_doctype }} · {{ task.context_record }}
						</span>
					</Tooltip>
				</dd>
			</template>
		</dl>

		<section class="flex flex-col gap-2">
			<div class="flex items-center justify-between">
				<h3 class="text-sm font-medium uppercase tracking-wide text-ink-gray-5">Description</h3>
				<Button v-if="editable && !editingDescription" variant="ghost" :label="task.description ? 'Edit' : 'Add'" @click="startEditingDescription" />
			</div>
			<template v-if="editingDescription">
				<RichTextEditor v-model="draftDescription" placeholder="Context, acceptance criteria, links" autofocus />
				<div class="flex justify-end gap-2">
					<Button label="Cancel" @click="editingDescription = false" />
					<Button variant="solid" label="Save" :loading="saving" @click="saveDescription" />
				</div>
			</template>
			<div
				v-else-if="task.description"
				:class="['prose prose-sm max-w-none text-ink-gray-8', editable && 'cursor-text rounded-md hover:bg-surface-gray-1']"
				:title="editable ? 'Click to edit' : undefined"
				@click="editable && startEditingDescription()"
				v-html="task.description"
			/>
			<button v-else-if="editable" type="button" class="rounded-md border border-dashed border-outline-gray-2 px-3 py-3 text-left text-base text-ink-gray-4 hover:border-outline-gray-3" @click="startEditingDescription">
				Add a description…
			</button>
			<p v-else class="text-base text-ink-gray-4">No description.</p>
		</section>
	</div>
</template>

<script setup>
import { computed, ref } from 'vue'
import { showToast } from '@/utils/toast'
import { Button, DatePicker, FormControl, Tooltip } from 'frappe-ui'
import Icon from '@/components/Icon.vue'
import AvatarStack from '@/components/ui/AvatarStack.vue'
import Chip from '@/components/ui/Chip.vue'
import PeoplePicker from '@/components/ui/PeoplePicker.vue'
import Picker from '@/components/ui/Picker.vue'
import RichTextEditor from '@/components/ui/RichTextEditor.vue'
import { callForTask } from '@/api'
import { emitChange } from '@/realtime'
import { formatDate, toISODateTime } from '@/design/dates'
import { atMinutes, clockLabel, formatDuration, minutesOfDay, plannedDuration, sizeDuration } from '@/design/schedule'
import { priorityMeta } from '@/design/priority'
import { moduleOptions, projectOptions, sizeLabel, sizeOptions, useMeta } from '@/stores/meta'

const props = defineProps({ detail: { type: Object, required: true } })

// The timeline reads the slot, so it is editable here too: a start time every
// quarter of an hour through the day, and the lengths a task usually takes.
const START_OPTIONS = [
	{ label: 'Any time', value: '' },
	...Array.from({ length: (22 - 6) * 4 }, (_, step) => 6 * 60 + step * 15).map((minutes) => ({
		label: clockLabel(minutes),
		value: minutes,
	})),
]
const DURATION_OPTIONS = [15, 30, 45, 60, 90, 120, 180, 240, 360, 480].map((minutes) => ({
	label: formatDuration(minutes),
	value: minutes,
}))

const meta = useMeta()
const saving = ref(false)
const editingDescription = ref(false)
const draftDescription = ref('')

const task = computed(() => props.detail.task)
const editable = computed(() => props.detail.can_edit)
const assigneeUsers = computed(() => (task.value.assignees || []).map((person) => person.user))
const ownerName = computed(
	() => meta.users.find((person) => person.user === task.value.project_owner)?.full_name || task.value.project_owner || '—',
)
const deskLink = computed(
	() => `/app/${task.value.context_doctype.toLowerCase().replace(/ /g, '-')}/${encodeURIComponent(task.value.context_record)}`,
)

const startMinutes = computed(() =>
	task.value.planned_start ? minutesOfDay(new Date(String(task.value.planned_start).replace(' ', 'T'))) : null,
)
const durationMinutes = computed(() => plannedDuration(task.value))
const slotLabel = computed(() => {
	if (startMinutes.value === null) return 'Any time'
	return `${clockLabel(startMinutes.value)}–${clockLabel(startMinutes.value + durationMinutes.value)}`
})

/** Save the slot from whichever half the person changed, keeping the other. */
function saveSlot({ startMin, durationMin }) {
	if (startMin === null) return save({ planned_start: null, planned_end: null })
	const start = startMin ?? startMinutes.value
	if (start === null || start === undefined) return undefined
	const length = durationMin ?? (startMinutes.value === null ? sizeDuration(task.value) : durationMinutes.value)
	return save({
		planned_start: toISODateTime(atMinutes(task.value.planned_date, start)),
		planned_end: toISODateTime(atMinutes(task.value.planned_date, start + length)),
	})
}

function dateOnly(value) {
	return value ? String(value).slice(0, 10) : ''
}

async function save(fields) {
	const unchanged = Object.entries(fields).every(([key, value]) => (task.value[key] || null) === (value || null))
	if (unchanged) return true
	saving.value = true
	try {
		await callForTask(task.value.name, 'ob_projects.api.tasks.update_task', { task_name: task.value.name, fields })
		emitChange('task', task.value.name)
		return true
	} catch (error) {
		showToast({ title: "Couldn't save the change", text: error.message, icon: 'x', iconClasses: 'text-ink-red-4' })
		return false
	} finally {
		saving.value = false
	}
}

async function assign(users) {
	const current = assigneeUsers.value
	if (users.length === current.length && users.every((user) => current.includes(user))) return
	try {
		await callForTask(task.value.name, 'ob_projects.api.tasks.assign_task', { task_name: task.value.name, assignees: users })
		emitChange('task', task.value.name)
	} catch (error) {
		showToast({ title: "Couldn't change the assignees", text: error.message, icon: 'x', iconClasses: 'text-ink-red-4' })
	}
}

function startEditingDescription() {
	draftDescription.value = task.value.description || ''
	editingDescription.value = true
}

async function saveDescription() {
	if (await save({ description: draftDescription.value })) editingDescription.value = false
}
</script>
