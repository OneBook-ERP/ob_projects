<template>
	<SettingsSection
		title="Teams"
		description="Who works together. Everyone's work carries a team, so sales, implementation and delivery each see their own boards. People can be in more than one."
		:read-only="!teams.can_manage"
	>
		<ul v-if="rows.length" class="flex flex-col divide-y divide-outline-gray-1 rounded-6 border border-outline-gray-2">
			<li v-for="(row, index) in rows" :key="row.key" class="flex flex-col gap-2 px-3 py-3">
				<div class="flex flex-wrap items-center gap-3">
					<div class="w-48">
						<TextInput v-model="row.team_name" :disabled="!teams.can_manage" placeholder="Team name" :aria-label="`Team ${index + 1} name`" />
					</div>
					<div class="min-w-40 flex-1">
						<TextInput v-model="row.description" :disabled="!teams.can_manage" placeholder="What they do" :aria-label="`What the ${row.team_name || 'team'} does`" />
					</div>
					<Tooltip v-if="teams.can_manage" text="Remove team">
						<Button variant="ghost" icon="lucide-trash-2" :label="`Remove ${row.team_name || 'team'}`" @click="remove(row)" />
					</Tooltip>
				</div>
				<PeoplePicker
					v-if="teams.can_manage"
					:model-value="row.members"
					placeholder="Nobody yet"
					@update:model-value="(users) => (row.members = users)"
				/>
				<p v-else class="text-sm text-ink-gray-6">{{ row.members.length }} people</p>
			</li>
		</ul>
		<p v-else class="text-base text-ink-gray-5">No teams yet. Everything belongs to everyone until you add one.</p>

		<Button v-if="teams.can_manage" class="self-start" variant="ghost" icon-left="lucide-plus" label="Add team" @click="add" />

		<template #actions>
			<Button label="Reset" :disabled="saving" @click="reset" />
			<Button variant="solid" label="Save teams" :loading="saving" @click="save" />
		</template>
	</SettingsSection>
</template>

<script setup>
import { ref, watch } from 'vue'
import { showToast } from '@/utils/toast'
import { Button, TextInput, Tooltip } from 'frappe-ui'
import SettingsSection from './SettingsSection.vue'
import PeoplePicker from '@/components/ui/PeoplePicker.vue'
import { deleteTeam, saveTeam, useTeams } from '@/stores/teams'

const teams = useTeams()
const rows = ref([])
const saving = ref(false)
let nextKey = 0

function reset() {
	rows.value = teams.teams.map((team) => ({
		key: nextKey++,
		name: team.name,
		team_name: team.team_name,
		description: team.description || '',
		members: team.members.map((person) => person.user),
	}))
}

watch(() => teams.teams, reset, { immediate: true })

function add() {
	rows.value.push({ key: nextKey++, name: null, team_name: '', description: '', members: [] })
}

async function remove(row) {
	if (!row.name) {
		rows.value = rows.value.filter((item) => item.key !== row.key)
		return
	}
	try {
		await deleteTeam(row.name)
		showToast({ title: 'Team removed', icon: 'lucide-check' })
	} catch (error) {
		showToast({ title: "Couldn't remove the team", text: error.message, icon: 'lucide-x', iconClasses: 'text-ink-red-7' })
	}
}

async function save() {
	saving.value = true
	try {
		for (const row of rows.value) {
			if (!row.team_name.trim()) continue
			await saveTeam({
				name: row.name,
				team_name: row.team_name.trim(),
				description: row.description,
				members: row.members,
			})
		}
		showToast({ title: 'Teams saved', icon: 'lucide-check' })
	} catch (error) {
		showToast({ title: "Couldn't save the teams", text: error.message, icon: 'lucide-x', iconClasses: 'text-ink-red-7' })
	} finally {
		saving.value = false
	}
}
</script>
