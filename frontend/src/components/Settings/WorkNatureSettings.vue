<template>
	<SettingsSection
		title="Nature of work"
		description="What kind of work a task is: configuration, customisation, integration. Separate from the task type, which decides how the work is reviewed. Boards filter by it and GitHub issues carry it as a label."
		:read-only="!settings.can_manage"
	>
		<ul class="flex flex-col divide-y divide-outline-gray-1 rounded-6 border border-outline-gray-2">
			<li v-for="(row, index) in rows" :key="row.key" class="flex flex-wrap items-center gap-3 px-3 py-2">
				<div class="w-48">
					<TextInput v-model="row.nature" :disabled="!settings.can_manage" placeholder="Nature" :aria-label="`Nature ${index + 1}`" />
				</div>
				<div class="min-w-40 flex-1">
					<TextInput v-model="row.description" :disabled="!settings.can_manage" placeholder="What this kind of work is" :aria-label="`Description for ${row.nature || 'new nature'}`" />
				</div>
				<span class="w-16 text-right text-xs tabular-nums text-ink-gray-5">{{ row.in_use ? `${row.in_use} tasks` : 'Unused' }}</span>
				<template v-if="settings.can_manage">
					<Tooltip text="Move up">
						<Button variant="ghost" icon="lucide-arrow-up" :disabled="index === 0" :label="`Move ${row.nature || 'nature'} up`" @click="move(index, -1)" />
					</Tooltip>
					<Tooltip :text="row.in_use ? `Used by ${row.in_use} tasks` : 'Remove'">
						<Button variant="ghost" icon="lucide-trash-2" :disabled="Boolean(row.in_use)" :label="`Remove ${row.nature || 'nature'}`" @click="rows.splice(index, 1)" />
					</Tooltip>
				</template>
			</li>
		</ul>
		<Button v-if="settings.can_manage" class="self-start" variant="ghost" icon-left="lucide-plus" label="Add nature" @click="rows.push({ key: nextKey++, name: null, nature: '', description: '', in_use: 0 })" />

		<template #actions>
			<Button label="Reset" :disabled="saving" @click="reset" />
			<Button variant="solid" label="Save" :loading="saving" @click="save" />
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
	rows.value = props.settings.work_natures.map((row) => ({ ...row, key: nextKey++ }))
}

watch(() => props.settings.work_natures, reset, { immediate: true })

function move(index, step) {
	const [row] = rows.value.splice(index, 1)
	rows.value.splice(index + step, 0, row)
}

async function save() {
	saving.value = true
	try {
		const result = await call('ob_projects.api.settings.save_work_natures', {
			natures: rows.value.map(({ name, nature, description }) => ({ name, nature, description })),
		})
		emit('saved', result)
		showToast({ title: 'Natures of work saved', icon: 'lucide-check' })
	} catch (error) {
		showToast({ title: "Couldn't save the natures of work", text: error.message, icon: 'lucide-x', iconClasses: 'text-ink-red-7' })
	} finally {
		saving.value = false
	}
}
</script>
