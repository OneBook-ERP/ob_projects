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

		<label class="flex items-start gap-2 text-base text-ink-gray-8">
			<input v-model="createReviews" type="checkbox" class="mt-1" :disabled="!settings.can_manage" />
			<span>
				Give the project owner a task for each review
				<span class="block text-sm text-ink-gray-5">
					Submitting work for review adds "Review: …" to the owner's day, so the review is tracked and its time
					logged. It closes itself when they approve or send the work back.
				</span>
			</span>
		</label>
		<div v-if="createReviews" class="flex flex-col gap-1.5">
			<span class="text-xs text-ink-gray-5">How long a review takes</span>
			<div class="w-56">
				<FormControl
					type="select"
					:model-value="reviewSize"
					:options="sizeChoices"
					:disabled="!settings.can_manage"
					aria-label="Review task size"
					@update:model-value="(value) => (reviewSize = value)"
				/>
			</div>
		</div>

		<label class="flex items-start gap-2 text-base text-ink-gray-8">
			<input v-model="autoSubmit" type="checkbox" class="mt-1" :disabled="!settings.can_manage" />
			<span>
				Submit unsubmitted days automatically
				<span class="block text-sm text-ink-gray-5">
					At the time below, anyone who has not submitted their previous working day gets it submitted from their My Day,
					and a notification saying so. A day submitted for someone does not count towards their streak.
				</span>
			</span>
		</label>
		<div v-if="autoSubmit" class="flex flex-col gap-1.5">
			<span class="text-xs text-ink-gray-5">Submit at</span>
			<input
				v-model="autoSubmitTime"
				type="time"
				step="900"
				class="w-32 rounded-5 border border-outline-gray-2 bg-surface-base px-2 py-1.5 text-base text-ink-gray-8"
				:disabled="!settings.can_manage"
				aria-label="Time to submit unsubmitted days"
			/>
			<p class="text-sm text-ink-gray-5">Checked every quarter hour, so it runs within 15 minutes of this time.</p>
		</div>

		<ul class="flex flex-col divide-y divide-outline-gray-1 rounded-6 border border-outline-gray-2">
			<li v-for="row in rows" :key="row.task_type" class="flex flex-wrap items-center gap-3 px-3 py-2">
				<span class="w-48 truncate text-sm-medium text-ink-gray-9">{{ row.task_type }}</span>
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
const createReviews = ref(true)
const reviewSize = ref(null)
const autoSubmit = ref(false)
const autoSubmitTime = ref('12:00')
const saving = ref(false)

const activityOptions = computed(() => props.settings.activity_types.map((name) => ({ label: name, value: name })))
const sizeChoices = computed(() => props.settings.task_sizes.map((size) => ({ label: `${size.size} · ${size.estimate}`, value: size.name })))

function reset() {
	defaultActivity.value = props.settings.default_activity_type
	createReviews.value = props.settings.create_review_tasks
	reviewSize.value = props.settings.review_task_size
	autoSubmit.value = props.settings.auto_submit_timesheets
	autoSubmitTime.value = props.settings.auto_submit_time || '12:00'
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
			create_review_tasks: createReviews.value,
			review_task_size: reviewSize.value,
			auto_submit_timesheets: autoSubmit.value,
			auto_submit_time: autoSubmitTime.value,
		})
		emit('saved', result)
		showToast({ title: 'Timesheet settings saved', icon: 'lucide-check' })
	} catch (error) {
		showToast({ title: "Couldn't save the timesheet settings", text: error.message, icon: 'lucide-x', iconClasses: 'text-ink-red-7' })
	} finally {
		saving.value = false
	}
}
</script>
