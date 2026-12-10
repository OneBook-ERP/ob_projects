<template>
	<div class="flex flex-col gap-6">
		<div v-if="detail.is_internal && task.bounce_count && task.last_rejection_reason" class="rounded-5 bg-surface-red-1 px-3 py-2.5">
			<p class="text-sm-medium text-ink-red-7">
				Sent back {{ task.bounce_count === 1 ? 'once' : `${task.bounce_count} times` }} — latest feedback
			</p>
			<p class="mt-1 whitespace-pre-line text-base text-ink-gray-8">{{ task.last_rejection_reason }}</p>
			<ShotStrip :shots="latestRejectionShots" />
		</div>

		<button
			v-if="task.parent_task"
			type="button"
			class="flex items-center gap-1.5 self-start rounded-4 bg-surface-gray-2 px-2 py-1 text-sm text-ink-gray-7 hover:bg-surface-gray-3"
			@click="openTask(task.parent_task)"
		>
			<Icon icon="lucide-corner-left-up" class="size-3.5" />
			Part of {{ task.parent_task }}
		</button>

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
					<Chip v-else :tone="priorityMeta(task.priority).tone" icon="lucide-flag" :label="task.priority || 'Low'" />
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

			<dt class="text-ink-gray-5">Nature</dt>
			<dd>
				<Picker v-if="editable" :model-value="task.ob_work_nature" :options="natureOptions()" placeholder="Not set" @update:model-value="(value) => save({ ob_work_nature: value })" />
				<span v-else class="text-ink-gray-8">{{ task.ob_work_nature || '—' }}</span>
			</dd>

			<dt class="text-ink-gray-5">Module</dt>
			<dd>
				<Picker v-if="editable" :model-value="task.ob_module" :options="moduleOptions()" placeholder="No module" @update:model-value="(value) => save({ ob_module: value })" />
				<span v-else class="text-ink-gray-8">{{ task.ob_module || '—' }}</span>
			</dd>

			<template v-if="detail.repositories?.length">
				<dt class="text-ink-gray-5">Repository</dt>
				<dd>
					<Picker
						v-if="editable && !detail.github?.issue && detail.repositories.length > 1"
						:model-value="task.ob_repository"
						:options="detail.repositories.map((name) => ({ label: name, value: name }))"
						placeholder="Where the code goes"
						@update:model-value="(value) => save({ ob_repository: value })"
					/>
					<span v-else class="text-ink-gray-8">{{ task.ob_repository || '—' }}</span>
				</dd>
			</template>

			<dt class="text-ink-gray-5">Due date</dt>
			<dd>
				<DatePicker v-if="editable" :model-value="dateOnly(task.exp_end_date)" placeholder="No due date" clearable @change="(value) => save({ exp_end_date: value || null })" />
				<span v-else class="text-ink-gray-8">{{ task.exp_end_date ? formatDate(task.exp_end_date, { day: 'numeric', month: 'long', year: 'numeric' }) : '—' }}</span>
			</dd>

			<template v-if="detail.is_internal">
				<dt class="text-ink-gray-5">Sittings</dt>
				<dd>
					<ul v-if="sittings.length" class="flex flex-col gap-1">
						<li v-for="block in sittings" :key="block.name" class="flex flex-wrap items-center gap-x-2 text-ink-gray-8">
							<span class="tabular-nums">{{ formatDate(block.entry_date) }}</span>
							<span class="tabular-nums text-ink-gray-6">{{ formatTime(block.from_time) }}–{{ formatTime(block.to_time) }}</span>
							<span class="text-ink-gray-6">{{ block.person?.full_name }}</span>
							<Chip v-if="block.locked" tone="green" icon="lucide-check-check" label="Submitted" />
						</li>
					</ul>
					<span v-else class="text-ink-gray-4">Not on anyone's day yet — give it a time in My Day or Team.</span>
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
						class="inline-flex items-center gap-1 rounded-4 bg-surface-gray-2 px-1.5 py-0.5 text-sm text-ink-gray-7 hover:bg-surface-gray-3"
					>
						{{ task.context_doctype }} · {{ task.context_record }}
						<Icon icon="lucide-external-link" class="size-3" />
					</a>
					<Tooltip v-else text="You don't have access to this record">
						<span class="inline-flex cursor-not-allowed items-center gap-1 rounded-4 bg-surface-gray-1 px-1.5 py-0.5 text-sm text-ink-gray-4">
							{{ task.context_doctype }} · {{ task.context_record }}
						</span>
					</Tooltip>
				</dd>
			</template>
		</dl>

		<PartsPanel :detail="detail" />

		<section class="flex flex-col gap-2">
			<div class="flex items-center justify-between">
				<h3 class="text-sm-medium uppercase tracking-wide text-ink-gray-5">Description</h3>
				<Button v-if="editable && !editingDescription" variant="ghost" :label="task.description ? 'Edit' : 'Add'" @click="startEditingDescription" />
			</div>
			<template v-if="editingDescription">
				<RichTextEditor v-model="draftDescription" :upload-to="{ doctype: 'Task', docname: task.name }" placeholder="Context, acceptance criteria, links" autofocus />
				<div class="flex justify-end gap-2">
					<Button label="Cancel" @click="editingDescription = false" />
					<Button variant="solid" label="Save" :loading="saving" @click="saveDescription" />
				</div>
			</template>
			<div
				v-else-if="task.description"
				:class="['prose prose-sm max-w-none text-ink-gray-8', editable && 'cursor-text rounded-5 hover:bg-surface-gray-1']"
				:title="editable ? 'Click to edit' : undefined"
				@click="editable && startEditingDescription()"
				v-html="task.description"
			/>
			<button v-else-if="editable" type="button" class="rounded-5 border border-dashed border-outline-gray-2 px-3 py-3 text-left text-base text-ink-gray-4 hover:border-outline-gray-3" @click="startEditingDescription">
				Add a description…
			</button>
			<p v-else class="text-base text-ink-gray-4">No description.</p>
		</section>
	</div>
</template>

<script setup>
import { computed, ref } from 'vue'
import { showToast } from '@/utils/toast'
import { Button, DatePicker, Icon, Tooltip } from 'frappe-ui'
import AvatarStack from '@/components/ui/AvatarStack.vue'
import Chip from '@/components/ui/Chip.vue'
import PartsPanel from './PartsPanel.vue'
import PeoplePicker from '@/components/ui/PeoplePicker.vue'
import Picker from '@/components/ui/Picker.vue'
import RichTextEditor from '@/components/ui/RichTextEditor.vue'
import ShotStrip from './ShotStrip.vue'
import { callForTask } from '@/api'
import { useQuery } from '@/composables/useQuery'
import { useTaskDrawer } from '@/composables/useTaskDrawer'
import { emitChange } from '@/realtime'
import { formatDate, formatTime } from '@/design/dates'
import { priorityMeta } from '@/design/priority'
import { moduleOptions, natureOptions, projectOptions, sizeLabel, sizeOptions, useMeta } from '@/stores/meta'

const props = defineProps({ detail: { type: Object, required: true } })

const { openTask } = useTaskDrawer()
const meta = useMeta()
// Where the work sits on people's days: one row per sitting.
const sittingsQuery = useQuery('ob_projects.api.blocks.get_task_blocks', () => ({ task_name: props.detail.task.name }))
const sittings = computed(() => sittingsQuery.data || [])
const saving = ref(false)
const editingDescription = ref(false)
const draftDescription = ref('')

const task = computed(() => props.detail.task)
const editable = computed(() => props.detail.can_edit)
// The screenshots that came with the latest send-back, beside its words. The log
// is newest first; an older rejection's pictures would be the wrong ones here,
// so only the most recent send-back row counts, empty or not.
const REJECTIONS = ['Owner Rejected', 'Client Rejected']
const latestRejectionShots = computed(() => {
	const sendBack = (props.detail.cycle_log || []).find((row) => REJECTIONS.includes(row.to_status))
	return sendBack?.attachments || []
})
const assigneeUsers = computed(() => (task.value.assignees || []).map((person) => person.user))
const ownerName = computed(
	() => meta.users.find((person) => person.user === task.value.project_owner)?.full_name || task.value.project_owner || '—',
)
const deskLink = computed(
	() => `/app/${task.value.context_doctype.toLowerCase().replace(/ /g, '-')}/${encodeURIComponent(task.value.context_record)}`,
)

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
		showToast({ title: "Couldn't save the change", text: error.message, icon: 'lucide-x', iconClasses: 'text-ink-red-7' })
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
		showToast({ title: "Couldn't change the assignees", text: error.message, icon: 'lucide-x', iconClasses: 'text-ink-red-7' })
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
