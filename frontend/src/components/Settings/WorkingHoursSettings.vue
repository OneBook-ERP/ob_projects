<template>
	<SettingsSection
		title="Working hours"
		description="The Team view measures availability against these hours, and a salary becomes an hourly cost by them."
		:read-only="!settings.can_manage"
	>
		<div class="grid gap-4 sm:grid-cols-3">
			<Picker v-model="form.workday_start_hour" label="Day starts" :options="HOURS" />
			<Picker v-model="form.workday_end_hour" label="Day ends" :options="HOURS" />
			<FormControl v-model="form.capacity_hours" type="number" label="Hours of work per person" min="0.5" step="0.5" :disabled="!settings.can_manage" />
			<FormControl
				v-model="form.working_days_per_week"
				type="number"
				min="1"
				max="7"
				label="Working days a week"
				:disabled="!settings.can_manage"
				description="Six for a Monday to Saturday week"
			/>
			<FormControl
				v-model="form.overhead_multiplier"
				type="number"
				min="1"
				step="0.05"
				label="Overhead multiplier"
				:disabled="!settings.can_manage"
				description="1 costs people at salary; 1.4 adds 40%"
			/>
		</div>
		<p v-if="!valid" class="text-sm text-ink-red-7">The day must start before it ends, and the hours of work must fit inside it.</p>
		<Switch
			v-model="form.daily_digest"
			label="Send the morning digest"
			description="At 8:00 Monday to Saturday, each person gets a notification about tasks due today and overdue."
			:disabled="!settings.can_manage"
		/>

		<template #actions>
			<Button variant="solid" label="Save working hours" :disabled="!valid" :loading="saving" @click="save" />
		</template>
	</SettingsSection>
</template>

<script setup>
import { computed, reactive, ref, watch } from 'vue'
import { showToast } from '@/utils/toast'
import { Button, FormControl, Switch } from 'frappe-ui'
import Picker from '@/components/ui/Picker.vue'
import SettingsSection from './SettingsSection.vue'
import { call } from '@/api'
import { clockLabel } from '@/design/schedule'

const HOURS = Array.from({ length: 25 }, (_, hour) => ({ label: clockLabel(hour === 24 ? 23 * 60 + 59 : hour * 60), value: hour }))

const props = defineProps({ settings: { type: Object, required: true } })
const emit = defineEmits(['saved'])

const form = reactive({})
const saving = ref(false)

watch(
	() => props.settings,
	(settings) => Object.assign(form, {
		workday_start_hour: settings.workday_start_hour,
		workday_end_hour: settings.workday_end_hour,
		capacity_hours: settings.capacity_hours,
		working_days_per_week: settings.working_days_per_week,
		overhead_multiplier: settings.overhead_multiplier,
		daily_digest: settings.daily_digest,
	}),
	{ immediate: true },
)

const valid = computed(() => {
	const span = form.workday_end_hour - form.workday_start_hour
	return span > 0 && Number(form.capacity_hours) > 0 && Number(form.capacity_hours) <= span
})

async function save() {
	saving.value = true
	try {
		emit('saved', await call('ob_projects.api.settings.save_working_hours', {
				...form,
				capacity_hours: Number(form.capacity_hours),
				working_days_per_week: Number(form.working_days_per_week),
				overhead_multiplier: Number(form.overhead_multiplier),
			}))
		showToast({ title: 'Working hours saved', icon: 'lucide-check' })
	} catch (error) {
		showToast({ title: "Couldn't save the working hours", text: error.message, icon: 'lucide-x', iconClasses: 'text-ink-red-7' })
	} finally {
		saving.value = false
	}
}
</script>
