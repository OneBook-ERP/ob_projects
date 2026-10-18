<template>
	<Dialog v-model="state.open" title="New project" size="lg">
		<template #default>
			<form class="flex flex-col gap-4" @submit.prevent>
				<div class="flex flex-col gap-1.5">
					<span class="text-xs text-ink-gray-5">Who is it for?</span>
					<TabButtons v-model="form.engagement" :options="ENGAGEMENTS" />
					<p class="text-xs text-ink-gray-5">
						{{ form.engagement === 'Internal' ? 'Our own work: tasks are started and finished, with no review or UAT.' : 'Work for a client: tasks go through review, UAT and sign-off.' }}
					</p>
				</div>
				<FormControl v-model="form.project_name" label="Project name" :placeholder="form.engagement === 'Internal' ? 'e.g. Marketing — Q4 campaigns' : 'e.g. ERP rollout — phase 2'" autofocus />
				<div v-if="form.engagement !== 'Internal'">
					<Picker v-model="form.customer" label="Client" :options="customerOptions()" placeholder="Pick a client" />
					<button type="button" class="mt-1.5 text-xs text-ink-gray-5 underline-offset-2 hover:text-ink-gray-8 hover:underline" @click="openCreateClient">
						Client not listed? Add a client
					</button>
				</div>
				<div class="grid gap-4 sm:grid-cols-2">
					<Picker v-model="form.project_owner" label="Project owner" :options="userOptions()" placeholder="Reviews and approves work" />
					<Picker v-model="form.ob_team" label="Team" :options="teamOptions()" placeholder="Everyone" />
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
import { Button, DatePicker, Dialog, FormControl, TabButtons } from 'frappe-ui'
import { useRouter } from 'vue-router'
import Picker from '@/components/ui/Picker.vue'
import { call } from '@/api'
import { emitChange } from '@/realtime'
import { createState, openCreateClient } from '@/composables/useCreate'
import { useViewPrefs } from '@/composables/useViewPrefs'
import { session } from '@/stores/session'
import { customerOptions, reloadMeta, useMeta, userOptions } from '@/stores/meta'
import { teamOptions, useTeams } from '@/stores/teams'

const state = createState.project
const router = useRouter()
// Most people make one kind of project, so the dialog starts on the kind made last.
const last = useViewPrefs('new-project', { engagement: 'Client Project' })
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
			engagement: state.defaults.customer ? 'Client Project' : last.engagement,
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
		const internal = form.engagement === 'Internal'
		const project = await call('ob_projects.api.projects.create_project', {
			...form,
			customer: internal ? null : form.customer,
			expected_end_date: form.expected_end_date || null,
			estimated_hours: form.estimated_hours || 0,
		})
		await reloadMeta()
		state.open = false
		last.engagement = form.engagement
		emitChange('project', project.name)
		showToast({ title: 'Project created', text: project.project_name, icon: 'lucide-check' })
		router.push(`/projects/${encodeURIComponent(project.name)}`)
	} catch (error) {
		showToast({ title: "Couldn't create the project", text: error.message, icon: 'lucide-x', iconClasses: 'text-ink-red-7' })
	} finally {
		saving.value = false
	}
}
</script>
