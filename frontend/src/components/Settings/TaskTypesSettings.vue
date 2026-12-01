<template>
	<SettingsSection
		title="Task types"
		description="The kinds of work your team does. These are ERPNext Task Types, so Desk and reports use the same list. The role says whose share an hour on it earns in the Contribution report. Development work also opens a GitHub issue for each new task, on projects with a linked repository."
		:read-only="!settings.can_manage"
	>
		<ul class="flex flex-col divide-y divide-outline-gray-1 rounded-6 border border-outline-gray-2">
			<li v-for="(row, index) in rows" :key="row.key" class="flex flex-wrap items-center gap-x-3 gap-y-2 px-3 py-2">
				<span v-if="row.name" class="w-36 truncate text-sm-medium text-ink-gray-9">{{ row.name }}</span>
				<div v-else class="w-36">
					<TextInput v-model="row.label" placeholder="New type name" :aria-label="`New task type ${index + 1} name`" />
				</div>
				<div class="min-w-28 flex-1">
					<TextInput v-model="row.description" :disabled="!settings.can_manage" placeholder="What counts as this type" :aria-label="`Description for ${row.name || 'new type'}`" />
				</div>
				<div class="w-36">
					<FormControl
						type="select"
						:model-value="row.role || 'Development'"
						:options="ROLE_OPTIONS"
						:disabled="!settings.can_manage"
						:aria-label="`Contribution role for ${row.name || 'new type'}`"
						@update:model-value="(value) => (row.role = value)"
					/>
				</div>
				<span class="w-16 whitespace-nowrap text-right text-xs tabular-nums text-ink-gray-5">{{ row.in_use ? `${row.in_use} tasks` : 'Unused' }}</span>
				<Tooltip v-if="settings.can_manage" :text="row.in_use ? `Used by ${row.in_use} tasks` : 'Remove type'">
					<Button variant="ghost" icon="lucide-trash-2" :disabled="Boolean(row.in_use)" :label="`Remove ${row.name || 'new type'}`" @click="rows.splice(index, 1)" />
				</Tooltip>
			</li>
		</ul>
		<Button v-if="settings.can_manage" class="self-start" variant="ghost" icon-left="lucide-plus" label="Add type" @click="rows.push({ key: nextKey++, name: null, label: '', description: '', role: 'Development', in_use: 0 })" />

		<template #actions>
			<Button label="Reset" :disabled="saving" @click="reset" />
			<Button variant="solid" label="Save types" :loading="saving" @click="save" />
		</template>
	</SettingsSection>
</template>

<script setup>
import { ref, watch } from 'vue'
import { showToast } from '@/utils/toast'
import { Button, FormControl, TextInput, Tooltip } from 'frappe-ui'
import SettingsSection from './SettingsSection.vue'
import { call } from '@/api'

// Matches ROLES in ob_projects/api/settings.py.
const ROLE_OPTIONS = ['Development', 'Implementation', 'Not counted'].map((value) => ({ label: value, value }))

const props = defineProps({ settings: { type: Object, required: true } })
const emit = defineEmits(['saved'])

const rows = ref([])
const saving = ref(false)
let nextKey = 0

function reset() {
	rows.value = props.settings.task_types.map((type) => ({ ...type, key: nextKey++ }))
}

watch(() => props.settings.task_types, reset, { immediate: true })

async function save() {
	saving.value = true
	try {
		const result = await call('ob_projects.api.settings.save_task_types', {
			types: rows.value.map(({ name, label, description, role }) => ({ name, label, description, role })),
		})
		emit('saved', result)
		showToast({ title: 'Task types saved', icon: 'lucide-check' })
	} catch (error) {
		showToast({ title: "Couldn't save the task types", text: error.message, icon: 'lucide-x', iconClasses: 'text-ink-red-7' })
	} finally {
		saving.value = false
	}
}
</script>
