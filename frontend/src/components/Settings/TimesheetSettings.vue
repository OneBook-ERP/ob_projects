<template>
	<SettingsSection
		title="Timesheets"
		description="A day submitted from My Day becomes one ERPNext Timesheet. Every line needs an activity type, which is what the costing and billing rates hang off."
		:read-only="!settings.can_manage"
	>
		<div class="flex flex-col gap-1.5">
			<span class="text-xs text-ink-gray-5">Default activity</span>
			<div class="w-56">
				<FormControl
					type="select"
					:model-value="defaultActivity"
					:options="activityOptions"
					:disabled="!settings.can_manage"
					aria-label="Default activity type"
					@update:model-value="(value) => (defaultActivity = value)"
				/>
			</div>
			<p class="text-sm text-ink-gray-5">Used for a task type with no line of its own, and for time logged against no task.</p>
		</div>

		<ul class="flex flex-col divide-y divide-outline-gray-1 rounded-lg border border-outline-gray-2">
			<li v-for="row in rows" :key="row.task_type" class="flex flex-wrap items-center gap-3 px-3 py-2">
				<span class="w-48 truncate text-sm font-medium text-ink-gray-9">{{ row.task_type }}</span>
				<div class="w-56">
					<FormControl
						type="select"
						:model-value="row.activity_type"
						:options="activityOptions"
						:disabled="!settings.can_manage"
						:aria-label="`Activity for ${row.task_type}`"
						@update:model-value="(value) => (row.activity_type = value)"
					/>
				</div>
			</li>
		</ul>
		<p v-if="!rows.length" class="text-sm text-ink-gray-5">Add task types first; each one can then be logged as its own activity.</p>

		<template #actions>
			<Button label="Reset" :disabled="saving" @click="reset" />
			<Button variant="solid" label="Save timesheet settings" :loading="saving" @click="save" />
		</template>
	</SettingsSection>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { showToast } from '@/utils/toast'
import { Button, FormControl } from 'frappe-ui'
import SettingsSection from './SettingsSection.vue'
import { call } from '@/api'

const props = defineProps({ settings: { type: Object, required: true } })
const emit = defineEmits(['saved'])

const rows = ref([])
const defaultActivity = ref(null)
const saving = ref(false)

const activityOptions = computed(() => props.settings.activity_types.map((name) => ({ label: name, value: name })))

function reset() {
	defaultActivity.value = props.settings.default_activity_type
	const mapped = new Map(props.settings.activity_type_map.map((row) => [row.task_type, row.activity_type]))
	rows.value = props.settings.task_types.map((type) => ({
		task_type: type.name,
		activity_type: mapped.get(type.name) || props.settings.default_activity_type,
	}))
}

watch(() => props.settings, reset, { immediate: true })

async function save() {
	saving.value = true
	try {
		const result = await call('ob_projects.api.settings.save_timesheet_settings', {
			default_activity_type: defaultActivity.value,
			activity_type_map: rows.value,
		})
		emit('saved', result)
		showToast({ title: 'Timesheet settings saved', icon: 'check' })
	} catch (error) {
		showToast({ title: "Couldn't save the timesheet settings", text: error.message, icon: 'x', iconClasses: 'text-ink-red-4' })
	} finally {
		saving.value = false
	}
}
</script>
