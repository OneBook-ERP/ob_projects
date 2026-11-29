<template>
	<SettingsSection
		title="Contribution"
		description="How a project's value is credited across the people who won it, built it and rolled it out. A project can set its own split in Desk; this is the default."
		:read-only="!settings.can_manage"
	>
		<div class="grid gap-3 sm:grid-cols-3">
			<FormControl v-for="role in ROLES" :key="role.field" v-model="form[role.field]" type="number" :label="`${role.label} %`" min="0" max="100" step="5" :disabled="!settings.can_manage" />
		</div>
		<p :class="['text-sm', total === 100 ? 'text-ink-gray-5' : 'text-ink-red-7']">Adds up to {{ total }}%{{ total === 100 ? '' : ' — it must be 100%' }}.</p>
		<ul class="list-disc pl-5 text-sm text-ink-gray-6">
			<li><strong>Sales</strong> goes to the owner of the project's CRM deal, in the month the deal was won.</li>
			<li><strong>Development</strong> and <strong>Implementation</strong> go to whoever logged hours on that kind of task (set on each task type), in proportion to their hours.</li>
			<li>The value shared is the deal's implementation fee, or the project's contract value if the deal has none.</li>
		</ul>

		<template #actions>
			<Button label="Reset" :disabled="saving" @click="reset" />
			<Button variant="solid" label="Save split" :loading="saving" :disabled="total !== 100" @click="save" />
		</template>
	</SettingsSection>
</template>

<script setup>
import { computed, reactive, ref, watch } from 'vue'
import { Button, FormControl } from 'frappe-ui'
import SettingsSection from './SettingsSection.vue'
import { call } from '@/api'
import { showToast } from '@/utils/toast'

const ROLES = [
	{ label: 'Sales', field: 'sales_weight' },
	{ label: 'Development', field: 'development_weight' },
	{ label: 'Implementation', field: 'implementation_weight' },
]

const props = defineProps({ settings: { type: Object, required: true } })
const emit = defineEmits(['saved'])

const form = reactive({ sales_weight: 0, development_weight: 0, implementation_weight: 0 })
const saving = ref(false)
const total = computed(() => Math.round(ROLES.reduce((sum, role) => sum + Number(form[role.field] || 0), 0) * 100) / 100)

function reset() {
	Object.assign(form, props.settings.contribution_weights)
}

watch(() => props.settings.contribution_weights, reset, { immediate: true })

async function save() {
	saving.value = true
	try {
		emit('saved', await call('ob_projects.api.contribution.save_contribution_weights', { ...form }))
		showToast({ title: 'Split saved', icon: 'lucide-check' })
	} catch (error) {
		showToast({ title: "Couldn't save the split", text: error.message, icon: 'lucide-x', iconClasses: 'text-ink-red-7' })
	} finally {
		saving.value = false
	}
}
</script>
