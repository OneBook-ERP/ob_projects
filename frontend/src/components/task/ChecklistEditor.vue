<template>
	<div class="flex flex-col gap-3">
		<div v-if="items.length" class="flex items-center gap-3">
			<div class="h-1.5 flex-1 overflow-hidden rounded-full bg-surface-gray-3">
				<div
					:class="['h-full rounded-full transition-all', done === items.length ? 'bg-green-500' : 'bg-blue-500']"
					:style="{ width: `${(done / items.length) * 100}%` }"
				/>
			</div>
			<span class="text-sm tabular-nums text-ink-gray-5">{{ done }} of {{ items.length }} done</span>
		</div>

		<Draggable
			v-model="rows"
			item-key="name"
			handle=".drag-handle"
			:disabled="!editable || saving"
			tag="ul"
			class="flex flex-col"
			@end="save(rows)"
		>
			<template #item="{ element: item }">
				<li class="group flex items-center gap-2 rounded px-1 py-1 hover:bg-surface-gray-1">
					<Icon
						v-if="editable"
						icon="grip-vertical"
						class="drag-handle size-4 shrink-0 cursor-grab text-ink-gray-3 opacity-0 group-hover:opacity-100"
					/>
					<input
						:id="`checklist-${item.name}`"
						type="checkbox"
						class="size-4 shrink-0 rounded border-outline-gray-3 text-ink-gray-9 focus:ring-outline-gray-3"
						:checked="Boolean(item.is_complete)"
						:disabled="!editable"
						@change="toggle(item, $event.target.checked)"
					/>
					<label
						v-if="editingName !== item.name"
						:for="editable ? undefined : `checklist-${item.name}`"
						:class="['flex-1 text-base', item.is_complete ? 'text-ink-gray-4 line-through' : 'text-ink-gray-8', editable && 'cursor-text']"
						@click="editable && startEditing(item)"
					>
						{{ item.label }}
					</label>
					<input
						v-else
						v-model="editingLabel"
						class="flex-1 rounded border-outline-gray-3 bg-surface-white px-2 py-0.5 text-base focus:ring-outline-gray-3"
						aria-label="Edit checklist item"
						@keydown.enter.prevent="commitEdit(item)"
						@keydown.esc.prevent="editingName = null"
						@blur="commitEdit(item)"
					/>
					<button
						v-if="editable"
						type="button"
						class="rounded p-0.5 text-ink-gray-4 opacity-0 hover:text-ink-red-4 focus-visible:opacity-100 group-hover:opacity-100"
						:aria-label="`Delete ${item.label}`"
						@click="remove(item)"
					>
						<Icon icon="trash-2" class="size-3.5" />
					</button>
				</li>
			</template>
		</Draggable>

		<p v-if="!items.length && !editable" class="text-base text-ink-gray-5">No checklist for this task.</p>

		<form v-if="editable" class="flex gap-2" @submit.prevent="add">
			<TextInput v-model="newLabel" class="flex-1" placeholder="Add an item" aria-label="New checklist item" />
			<Button label="Add" :disabled="!newLabel.trim()" :loading="saving" @click="add" />
		</form>
	</div>
</template>

<script setup>
import { computed, nextTick, ref, watch } from 'vue'
import { showToast } from '@/utils/toast'
import Draggable from 'vuedraggable'
import { Button, TextInput } from 'frappe-ui'
import Icon from '@/components/Icon.vue'
import { callForTask } from '@/api'
import { emitChange } from '@/realtime'

const props = defineProps({
	taskName: { type: String, required: true },
	items: { type: Array, required: true },
	editable: { type: Boolean, default: false },
})

const rows = ref([])
const saving = ref(false)
const newLabel = ref('')
const editingName = ref(null)
const editingLabel = ref('')

watch(
	() => props.items,
	(items) => (rows.value = items.map((item) => ({ ...item }))),
	{ immediate: true },
)

const done = computed(() => rows.value.filter((item) => item.is_complete).length)
const items = computed(() => rows.value)

async function persist(method, params) {
	saving.value = true
	try {
		rows.value = await callForTask(props.taskName, method, { task_name: props.taskName, ...params })
		emitChange('task', props.taskName)
	} catch (error) {
		rows.value = props.items.map((item) => ({ ...item }))
		showToast({ title: "Couldn't update the checklist", text: error.message, icon: 'x', iconClasses: 'text-ink-red-4' })
	} finally {
		saving.value = false
	}
}

function save(list) {
	return persist('ob_projects.api.tasks.set_checklist', {
		items: list.map(({ label, is_complete }) => ({ label, is_complete })),
	})
}

function toggle(item, checked) {
	item.is_complete = checked ? 1 : 0
	persist('ob_projects.api.tasks.toggle_checklist_item', { row_name: item.name, is_complete: checked })
}

async function add() {
	const label = newLabel.value.trim()
	if (!label) return
	newLabel.value = ''
	await save([...rows.value, { label, is_complete: 0 }])
}

function remove(item) {
	save(rows.value.filter((row) => row.name !== item.name))
}

async function startEditing(item) {
	editingName.value = item.name
	editingLabel.value = item.label
	await nextTick()
	document.activeElement?.blur()
}

function commitEdit(item) {
	if (editingName.value !== item.name) return
	const label = editingLabel.value.trim()
	editingName.value = null
	if (label && label !== item.label) {
		save(rows.value.map((row) => (row.name === item.name ? { ...row, label } : row)))
	}
}
</script>
