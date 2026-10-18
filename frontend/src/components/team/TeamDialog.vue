<template>
	<Dialog v-model="open" :title="team ? `Edit ${team.team_name}` : 'New team'" size="lg">
		<template #default>
			<form class="flex flex-col gap-4" @submit.prevent>
				<FormControl v-model="name" label="Team" placeholder="Sales" :disabled="saving" />
				<FormControl v-model="description" label="What they do" placeholder="Quotations, demos and onboarding" :disabled="saving" />
				<div class="flex flex-col gap-1.5">
					<span class="text-xs text-ink-gray-5">Members</span>
					<PeoplePicker :model-value="members" placeholder="Nobody yet" :disabled="saving" @update:model-value="(users) => (members = users)" />
					<span class="text-xs text-ink-gray-4">People can be in more than one team.</span>
				</div>
				<FormControl
					v-model="shareOutside"
					type="checkbox"
					label="Share outside OB Projects"
					description="Other apps on this site, such as CRM, can show this team's projects and tasks."
					:disabled="saving"
				/>
			</form>
		</template>
		<template #actions>
			<div class="flex gap-2">
				<Button
					v-if="team"
					class="mr-auto"
					theme="red"
					variant="subtle"
					icon-left="lucide-trash-2"
					label="Remove team"
					:loading="removing"
					@click="remove"
				/>
				<Button label="Cancel" :disabled="saving" @click="open = false" />
				<Button variant="solid" :label="team ? 'Save team' : 'Create team'" :loading="saving" @click="save" />
			</div>
		</template>
	</Dialog>
</template>

<script setup>
import { ref, watch } from 'vue'
import { Button, Dialog, FormControl } from 'frappe-ui'
import PeoplePicker from '@/components/ui/PeoplePicker.vue'
import { deleteTeam, saveTeam } from '@/stores/teams'
import { showToast } from '@/utils/toast'

const props = defineProps({
	modelValue: { type: Boolean, default: false },
	// The team being edited, or nothing to make a new one.
	team: { type: Object, default: null },
})
const emit = defineEmits(['update:modelValue', 'saved'])

const open = ref(props.modelValue)
const name = ref('')
const description = ref('')
const members = ref([])
const shareOutside = ref(false)
const saving = ref(false)
const removing = ref(false)

watch(
	() => props.modelValue,
	(value) => (open.value = value),
)
watch(open, (value) => {
	emit('update:modelValue', value)
	if (value) fill()
})

function fill() {
	name.value = props.team?.team_name || ''
	description.value = props.team?.description || ''
	members.value = (props.team?.members || []).filter(Boolean).map((person) => person.user)
	shareOutside.value = Boolean(props.team?.share_outside)
}

async function save() {
	if (!name.value.trim()) {
		showToast({ title: 'Give the team a name', icon: 'lucide-circle-alert' })
		return
	}
	saving.value = true
	try {
		await saveTeam({
			name: props.team?.name || null,
			team_name: name.value.trim(),
			description: description.value,
			members: members.value,
			share_outside: shareOutside.value ? 1 : 0,
		})
		showToast({ title: props.team ? 'Team saved' : `${name.value.trim()} is a team`, icon: 'lucide-check' })
		emit('saved')
		open.value = false
	} catch (error) {
		showToast({ title: "Couldn't save the team", text: error.message, icon: 'lucide-x', iconClasses: 'text-ink-red-7' })
	} finally {
		saving.value = false
	}
}

async function remove() {
	removing.value = true
	try {
		await deleteTeam(props.team.name)
		showToast({ title: 'Team removed', icon: 'lucide-check' })
		emit('saved')
		open.value = false
	} catch (error) {
		// The API refuses while projects or tasks still carry the team; say which.
		showToast({ title: "Couldn't remove the team", text: error.message, icon: 'lucide-x', iconClasses: 'text-ink-red-7' })
	} finally {
		removing.value = false
	}
}
</script>
