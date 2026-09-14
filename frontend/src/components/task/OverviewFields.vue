<template>
	<div class="flex flex-col gap-6">
		<div v-if="detail.is_internal && task.bounce_count && task.last_rejection_reason" class="rounded-md bg-surface-red-1 px-3 py-2.5">
			<p class="text-xs font-medium text-ink-red-4">
				Sent back {{ task.bounce_count === 1 ? 'once' : `${task.bounce_count} times` }} — latest feedback
			</p>
			<p class="mt-1 whitespace-pre-line text-sm text-ink-gray-8">{{ task.last_rejection_reason }}</p>
		</div>

		<dl class="grid grid-cols-[7.5rem_minmax(0,1fr)] items-center gap-x-3 gap-y-2.5 text-sm">
			<dt class="text-ink-gray-5">Assignee</dt>
			<dd>
				<Picker v-if="editable" :model-value="assignee?.user" :options="userOptions()" placeholder="Unassigned" @update:model-value="assign" />
				<span v-else-if="assignee" class="flex items-center gap-2 text-ink-gray-8"><UserAvatar :person="assignee" size="xs" />{{ assignee.full_name }}</span>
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
			</template>

			<dt class="text-ink-gray-5">Type</dt>
			<dd>
				<Picker v-if="editable" :model-value="task.task_type" :options="meta.task_types" placeholder="No type" @update:model-value="(value) => save({ task_type: value })" />
				<span v-else class="text-ink-gray-8">{{ task.task_type || '—' }}</span>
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

			<template v-if="task.context_doctype && task.context_record">
				<dt class="text-ink-gray-5">Related record</dt>
				<dd>
					<a
						v-if="detail.context_record_visible"
						:href="deskLink"
						target="_blank"
						rel="noopener"
						class="inline-flex items-center gap-1 rounded bg-surface-gray-2 px-1.5 py-0.5 text-xs text-ink-gray-7 hover:bg-surface-gray-3"
					>
						{{ task.context_doctype }} · {{ task.context_record }}
						<Icon icon="external-link" class="size-3" />
					</a>
					<Tooltip v-else text="You don't have access to this record">
						<span class="inline-flex cursor-not-allowed items-center gap-1 rounded bg-surface-gray-1 px-1.5 py-0.5 text-xs text-ink-gray-4">
							{{ task.context_doctype }} · {{ task.context_record }}
						</span>
					</Tooltip>
				</dd>
			</template>
		</dl>

		<section class="flex flex-col gap-2">
			<div class="flex items-center justify-between">
				<h3 class="text-xs font-medium uppercase tracking-wide text-ink-gray-5">Description</h3>
				<Button v-if="editable && !editingDescription" size="sm" variant="ghost" :label="task.description ? 'Edit' : 'Add'" @click="startEditingDescription" />
			</div>
			<template v-if="editingDescription">
				<TextEditor
					:content="draftDescription"
					placeholder="Context, acceptance criteria, links"
					editor-class="prose prose-sm max-w-none min-h-[7rem] rounded-md border border-outline-gray-2 px-3 py-2 focus-within:border-outline-gray-4"
					:bubble-menu="true"
					autofocus
					@change="(value) => (draftDescription = value)"
				/>
				<div class="flex justify-end gap-2">
					<Button label="Cancel" @click="editingDescription = false" />
					<Button variant="solid" label="Save" :loading="saving" @click="saveDescription" />
				</div>
			</template>
			<div v-else-if="task.description" class="prose prose-sm max-w-none text-ink-gray-8" v-html="task.description" />
			<p v-else class="text-sm text-ink-gray-4">No description.</p>
		</section>
	</div>
</template>

<script setup>
import { computed, ref } from 'vue'
import { Button, DatePicker, TextEditor, Tooltip, toast } from 'frappe-ui'
import Icon from '@/components/Icon.vue'
import Picker from '@/components/ui/Picker.vue'
import UserAvatar from '@/components/ui/UserAvatar.vue'
import { call } from '@/api'
import { emitChange } from '@/realtime'
import { formatDate } from '@/design/dates'
import { projectOptions, useMeta, userOptions } from '@/stores/meta'

const props = defineProps({ detail: { type: Object, required: true } })

const meta = useMeta()
const saving = ref(false)
const editingDescription = ref(false)
const draftDescription = ref('')

const task = computed(() => props.detail.task)
const editable = computed(() => props.detail.can_edit)
const assignee = computed(() => task.value.assignees?.[0] || null)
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
	if (unchanged) return
	saving.value = true
	try {
		await call('ob_projects.api.tasks.update_task', { task_name: task.value.name, fields })
		emitChange('task', task.value.name)
		return true
	} catch (error) {
		toast({ title: "Couldn't save the change", text: error.message, icon: 'x', iconClasses: 'text-ink-red-4' })
		return false
	} finally {
		saving.value = false
	}
}

async function assign(user) {
	if (!user || user === assignee.value?.user) return
	try {
		await call('ob_projects.api.tasks.assign_task', { task_name: task.value.name, assignee: user })
		emitChange('task', task.value.name)
	} catch (error) {
		toast({ title: "Couldn't assign the task", text: error.message, icon: 'x', iconClasses: 'text-ink-red-4' })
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
