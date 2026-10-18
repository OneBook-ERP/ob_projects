<template>
	<SettingsSection
		title="Streaks and perks"
		description="A day is kept when someone submits it with nothing overdue. A run of kept days earns a milestone — what the perk is, is yours to decide. Team milestones need every member to keep the day."
		:read-only="!teams.can_manage"
	>
		<ul v-if="rows.length" class="flex flex-col divide-y divide-outline-gray-1 rounded-6 border border-outline-gray-2">
			<li v-for="(row, index) in rows" :key="row.key" class="flex flex-wrap items-center gap-3 px-3 py-3">
				<div class="w-44">
					<TextInput v-model="row.title" :disabled="!teams.can_manage" placeholder="Kept the week" :aria-label="`Milestone ${index + 1} name`" />
				</div>
				<div class="w-36">
					<FormControl
						type="select"
						:model-value="row.scope"
						:options="['Person', 'Team']"
						:disabled="!teams.can_manage"
						:aria-label="`Who keeps ${row.title || 'this milestone'}`"
						@update:model-value="(value) => (row.scope = value)"
					/>
				</div>
				<div class="w-24">
					<TextInput v-model="row.days" type="number" :disabled="!teams.can_manage" :aria-label="`Days for ${row.title || 'this milestone'}`" />
				</div>
				<div class="min-w-48 flex-1">
					<TextInput v-model="row.reward" :disabled="!teams.can_manage" placeholder="What they get" :aria-label="`Reward for ${row.title || 'this milestone'}`" />
				</div>
				<Tooltip v-if="teams.can_manage" text="Remove milestone">
					<Button variant="ghost" icon="lucide-trash-2" :label="`Remove ${row.title || 'milestone'}`" @click="remove(row)" />
				</Tooltip>
			</li>
		</ul>
		<p v-else class="text-base text-ink-gray-5">No milestones. Streaks still count; nothing is promised for them.</p>

		<Button v-if="teams.can_manage" class="self-start" variant="ghost" icon-left="lucide-plus" label="Add milestone" @click="add" />

		<template #actions>
			<Button label="Reset" :disabled="saving" @click="reset" />
			<Button variant="solid" label="Save milestones" :loading="saving" @click="save" />
		</template>
	</SettingsSection>
</template>

<script setup>
import { ref } from 'vue'
import { Button, FormControl, TextInput, Tooltip } from 'frappe-ui'
import SettingsSection from './SettingsSection.vue'
import { call, get } from '@/api'
import { useTeams } from '@/stores/teams'
import { showToast } from '@/utils/toast'

const teams = useTeams()
const rows = ref([])
const saving = ref(false)
let nextKey = 0

function fill(list) {
	rows.value = list.map((row) => ({
		key: nextKey++,
		name: row.name,
		title: row.title,
		scope: row.scope,
		days: row.days,
		reward: row.reward || '',
	}))
}

async function reset() {
	fill(await get('ob_projects.api.streaks.get_milestones'))
}
reset()

function add() {
	rows.value.push({ key: nextKey++, name: null, title: '', scope: 'Person', days: 6, reward: '' })
}

async function remove(row) {
	if (!row.name) {
		rows.value = rows.value.filter((item) => item.key !== row.key)
		return
	}
	try {
		fill(await call('ob_projects.api.streaks.delete_milestone', { name: row.name }))
		showToast({ title: 'Milestone removed', icon: 'lucide-check' })
	} catch (error) {
		showToast({ title: "Couldn't remove it", text: error.message, icon: 'lucide-x', iconClasses: 'text-ink-red-7' })
	}
}

async function save() {
	saving.value = true
	try {
		let latest = null
		for (const row of rows.value) {
			if (!row.title.trim()) continue
			latest = await call('ob_projects.api.streaks.save_milestone', {
				name: row.name,
				title: row.title.trim(),
				scope: row.scope,
				days: row.days,
				reward: row.reward,
			})
		}
		if (latest) fill(latest)
		showToast({ title: 'Milestones saved', icon: 'lucide-check' })
	} catch (error) {
		showToast({ title: "Couldn't save them", text: error.message, icon: 'lucide-x', iconClasses: 'text-ink-red-7' })
	} finally {
		saving.value = false
	}
}
</script>
