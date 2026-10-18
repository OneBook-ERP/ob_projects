<template>
	<!-- Only shown when a team is in scope: an invisible filter is a bug report
	waiting to happen, and a site with one team never sees this at all. -->
	<div v-if="team" class="flex items-center gap-1 rounded-5 bg-surface-gray-2 pl-2 pr-1 py-1">
		<Icon icon="lucide-users-round" class="size-3.5 shrink-0 text-ink-gray-6" />
		<router-link to="/team" class="text-sm-medium text-ink-gray-7 hover:underline">{{ team.team_name }}</router-link>
		<Button variant="ghost" icon="lucide-x" label="Show every team" @click="setTeam(null)" />
	</div>
</template>

<script setup>
import { computed } from 'vue'
import { Button, Icon } from 'frappe-ui'
import { setTeam, useTeams } from '@/stores/teams'

const teams = useTeams()
const team = computed(() => teams.teams.find((row) => row.name === teams.current) || null)
</script>
