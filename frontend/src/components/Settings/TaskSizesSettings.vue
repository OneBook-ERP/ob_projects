<template>
	<SettingsSection
		title="Task sizes"
		description="How big a task is. The estimate is shown on cards; minutes set the task's expected time and its default slot on the Team timeline."
		:read-only="!settings.can_manage"
	>
		<div class="overflow-x-auto">
			<table class="w-full min-w-[520px] text-sm text-ink-gray-8">
				<thead>
					<tr class="text-left text-xs text-ink-gray-5">
						<th scope="col" class="pb-2 pr-3 font-medium">Size</th>
						<th scope="col" class="pb-2 pr-3 font-medium">Estimate shown</th>
						<th scope="col" class="pb-2 pr-3 font-medium">Minutes</th>
						<th scope="col" class="pb-2 pr-3 font-medium">Tasks</th>
						<th scope="col" class="pb-2"><span class="sr-only">Remove</span></th>
					</tr>
				</thead>
				<tbody>
					<tr v-for="(row, index) in rows" :key="row.key" class="align-middle">
						<td class="py-1 pr-3"><TextInput v-model="row.size" :disabled="!settings.can_manage" :aria-label="`Size ${index + 1} name`" placeholder="XL" /></td>
						<td class="py-1 pr-3"><TextInput v-model="row.estimate" :disabled="!settings.can_manage" :aria-label="`Size ${index + 1} estimate`" placeholder="4+ hours" /></td>
						<td class="w-28 py-1 pr-3"><TextInput v-model="row.minutes" type="number" min="1" :disabled="!settings.can_manage" :aria-label="`Size ${index + 1} minutes`" /></td>
						<td class="w-16 py-1 pr-3 tabular-nums text-ink-gray-6">{{ row.in_use || '—' }}</td>
						<td class="w-10 py-1 text-right">
							<Tooltip v-if="settings.can_manage" :text="row.in_use ? `Used by ${row.in_use} tasks` : 'Remove size'">
								<Button variant="ghost" icon="lucide-trash-2" :disabled="Boolean(row.in_use)" :label="`Remove size ${row.size}`" @click="rows.splice(index, 1)" />
							</Tooltip>
						</td>
					</tr>
				</tbody>
			</table>
		</div>
		<Button v-if="settings.can_manage" class="self-start" variant="ghost" icon-left="lucide-plus" label="Add size" @click="addRow" />

		<template #actions>
			<Button label="Reset" :disabled="saving" @click="reset" />
			<Button variant="solid" label="Save sizes" :loading="saving" @click="save" />
		</template>
	</SettingsSection>
</template>

<script setup>
import { ref, watch } from 'vue'
import { showToast } from '@/utils/toast'
import { Button, TextInput, Tooltip } from 'frappe-ui'
import SettingsSection from './SettingsSection.vue'
import { call } from '@/api'

const props = defineProps({ settings: { type: Object, required: true } })
const emit = defineEmits(['saved'])

const rows = ref([])
const saving = ref(false)
let nextKey = 0

function reset() {
	rows.value = props.settings.task_sizes.map((size) => ({ ...size, key: nextKey++ }))
}

watch(() => props.settings.task_sizes, reset, { immediate: true })

function addRow() {
	rows.value.push({ key: nextKey++, name: null, size: '', estimate: '', minutes: 60, in_use: 0 })
}

async function save() {
	saving.value = true
	try {
		const result = await call('ob_projects.api.settings.save_task_sizes', {
			sizes: rows.value.map(({ name, size, estimate, minutes }) => ({ name, size, estimate, minutes: Number(minutes) })),
		})
		emit('saved', result)
		showToast({ title: 'Task sizes saved', icon: 'lucide-check' })
	} catch (error) {
		showToast({ title: "Couldn't save the sizes", text: error.message, icon: 'lucide-x', iconClasses: 'text-ink-red-7' })
	} finally {
		saving.value = false
	}
}
</script>
