<template>
	<Dropdown v-if="teams.teams.length > 1" :options="options" side="top" align="start">
		<template #default="{ open }">
			<button
				type="button"
				:class="[
					'flex w-full items-center gap-2 rounded-md px-2 py-1.5 text-left text-sm transition-colors hover:bg-surface-gray-3 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3',
					open && 'bg-surface-gray-3',
				]"
				:aria-label="`Showing ${label}. Change team`"
			>
				<Icon icon="users-round" class="size-4 shrink-0 text-ink-gray-6" />
				<span class="min-w-0 flex-1 truncate text-ink-gray-7">{{ label }}</span>
				<Icon icon="chevron-up" class="size-3.5 shrink-0 text-ink-gray-5" />
			</button>
		</template>
	</Dropdown>
</template>

<script setup>
import { computed } from 'vue'
import { Dropdown } from 'frappe-ui'
import Icon from '@/components/Icon.vue'
import { setTeam, useTeams } from '@/stores/teams'

const teams = useTeams()

const label = computed(
	() => teams.teams.find((team) => team.name === teams.current)?.team_name || 'All teams',
)

const options = computed(() => [
	{
		label: 'All teams',
		icon: teams.current ? undefined : 'check',
		onClick: () => setTeam(null),
	},
	...teams.teams.map((team) => ({
		label: team.is_mine ? `${team.team_name} · yours` : team.team_name,
		icon: teams.current === team.name ? 'check' : undefined,
		onClick: () => setTeam(team.name),
	})),
])
</script>
