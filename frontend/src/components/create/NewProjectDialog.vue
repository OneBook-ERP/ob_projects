<template>
	<Dialog v-model="state.open" :options="{ title: 'New project', size: 'lg' }">
		<template #body-content>
			<form class="flex flex-col gap-4" @submit.prevent>
				<FormControl v-model="form.project_name" label="Project name" placeholder="e.g. ERP rollout — phase 2" autofocus />
				<div>
					<Picker v-model="form.customer" label="Client" :options="customerOptions()" placeholder="Pick a client" />
					<button type="button" class="mt-1.5 text-xs text-ink-gray-5 underline-offset-2 hover:text-ink-gray-8 hover:underline" @click="openCreateClient">
						Client not listed? Add a client
					</button>
				</div>
				<div class="grid gap-4 sm:grid-cols-2">
					<Picker v-model="form.project_owner" label="Project owner" :options="userOptions()" placeholder="Reviews and approves work" />
					<Picker v-model="form.ob_team" label="Team" :options="teamOptions()" placeholder="Everyone" />
					<Picker v-model="form.engagement" label="Engagement" :options="ENGAGEMENTS" />
					<Picker v-model="form.delivery_stage" label="Delivery stage" :options="meta.delivery_stages" />
					<DatePicker v-model="form.expected_end_date" label="Target go-live" placeholder="No date yet" />
					<FormControl
						v-model="form.estimated_hours"
						type="number"
						min="0"
						step="0.5"
						label="Estimated effort (hours)"
						placeholder="e.g. 80"
					/>
				</div>
			</form>
		</template>
		<template #actions="{ close }">
			<div class="flex justify-end gap-2">
				<Button label="Cancel" @click="close" />
				<Button variant="solid" label="Create project" :disabled="!valid" :loading="saving" @click="submit" />
			</div>
		</template>
	</Dialog>
</template>

<script setup>
import { computed, reactive, ref, watch } from 'vue'
import { showToast } from '@/utils/toast'
import { Button, DatePicker, Dialog, FormControl } from 'frappe-ui'
import Picker from '@/components/ui/Picker.vue'
import { call } from '@/api'
import { emitChange } from '@/realtime'
import { createState, openCreateClient } from '@/composables/useCreate'
import { session } from '@/stores/session'
import { customerOptions, reloadMeta, useMeta, userOptions } from '@/stores/meta'
import { teamOptions, useTeams } from '@/stores/teams'

const state = createState.project
const meta = useMeta()
const teams = useTeams()
const ENGAGEMENTS = [
	{ label: 'Client project', value: 'Client Project' },
	{ label: 'Internal', value: 'Internal' },
]
const saving = ref(false)
const form = reactive({})

watch(
	() => state.open,
	(open) => {
		if (!open) return
		Object.assign(form, {
			project_name: '',
			customer: state.defaults.customer || null,
			project_owner: session.user,
			delivery_stage: 'Onboarding',
			ob_team: teams.current || null,
			engagement: 'Client Project',
			expected_end_date: '',
			estimated_hours: '',
		})
	},
)

const valid = computed(() => form.project_name?.trim() && (form.customer || form.engagement === 'Internal'))

async function submit() {
	if (!valid.value || saving.value) return
	saving.value = true
	try {
		const project = await call('ob_projects.api.projects.create_project', {
			...form,
			expected_end_date: form.expected_end_date || null,
			estimated_hours: form.estimated_hours || 0,
		})
		await reloadMeta()
		state.open = false
		emitChange('project', project.name)
		showToast({ title: 'Project created', text: project.project_name, icon: 'check' })
	} catch (error) {
		showToast({ title: "Couldn't create the project", text: error.message, icon: 'x', iconClasses: 'text-ink-red-4' })
	} finally {
		saving.value = false
	}
}
</script>
