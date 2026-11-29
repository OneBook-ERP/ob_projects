<template>
	<div class="flex h-full min-h-0 flex-col">
		<PageHeader :title="title" :subtitle="subtitle">
			<template #controls>
				<TabButtons v-model="prefs.view" :options="VIEWS" />
				<TabButtons v-model="groupBy" :options="groupings" />
				<TeamScopeChip v-if="isTeam" />
				<!-- Whoever runs the standup steps through each person's board in turn. -->
				<div v-else-if="session.can_manage" class="w-56 2xl:w-72">
					<Picker :model-value="person" :options="userOptions()" placeholder="Me" @update:model-value="(value) => (person = value)" />
				</div>
			</template>
		</PageHeader>

		<AsyncState :status="board.status" :error="board.error" :empty="!tasks.length" @retry="board.reload">
			<template #empty>
				<EmptyState icon="lucide-circle-check" title="Clear runway" :message="isTeam ? 'Nobody on this team has anything planned today or stuck.' : 'Nothing planned for today and nothing stuck.'" />
			</template>
			<KanbanBoard :tasks="tasks" :group-by="groupBy" show-project />
		</AsyncState>
	</div>
</template>

<script setup>
import { computed, ref } from 'vue'
import { TabButtons } from 'frappe-ui'
import KanbanBoard from '@/components/board/KanbanBoard.vue'
import TeamScopeChip from '@/components/shell/TeamScopeChip.vue'
import AsyncState from '@/components/ui/AsyncState.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import Picker from '@/components/ui/Picker.vue'
import { useQuery } from '@/composables/useQuery'
import { useViewPrefs } from '@/composables/useViewPrefs'
import { todayISO } from '@/design/dates'
import { CALM_REASONS } from '@/design/reasons'
import { meta, useMeta, userOptions } from '@/stores/meta'
import { session } from '@/stores/session'
import { useTeams } from '@/stores/teams'
import { onChange } from '@/realtime'

if (session.can_manage) useMeta()

const VIEWS = [
	{ label: 'Person', value: 'mine' },
	{ label: 'Team', value: 'team' },
]
const BY_REASON = { label: 'Reason', value: 'reason' }
const BY_PROJECT = { label: 'Project', value: 'project' }
const BY_STATUS = { label: 'Status', value: 'status' }

// Each view keeps its own grouping: a person's board is about why, the team's about who.
const prefs = useViewPrefs('standup', { view: 'mine', mineGroupBy: 'reason', teamGroupBy: 'assignee' })
const teams = useTeams()
const person = ref(null)

const isTeam = computed(() => prefs.view === 'team')
const groupings = computed(() =>
	isTeam.value ? [{ label: 'Person', value: 'assignee' }, BY_REASON, BY_PROJECT, BY_STATUS] : [BY_REASON, BY_PROJECT, BY_STATUS],
)
const groupBy = computed({
	get: () => (isTeam.value ? prefs.teamGroupBy : prefs.mineGroupBy),
	set: (value) => (isTeam.value ? (prefs.teamGroupBy = value) : (prefs.mineGroupBy = value)),
})

const board = useQuery(
	() => (isTeam.value ? 'ob_projects.api.standup.get_team_standup' : 'ob_projects.api.boards.get_standup_radar'),
	() => (isTeam.value ? { team: teams.current, date: todayISO() } : { user: person.value, date: todayISO() }),
)
onChange('task', board.reload)
onChange('block', board.reload)

const tasks = computed(() => board.data || [])

const title = computed(() => {
	if (isTeam.value || !person.value) return 'Standup'
	return `Standup · ${meta.users.find((user) => user.user === person.value)?.full_name || person.value}`
})
const subtitle = computed(() => {
	const date = new Date().toLocaleDateString(undefined, { weekday: 'long', day: 'numeric', month: 'short' })
	if (!board.loaded) return date
	const stuck = tasks.value.filter((task) => !CALM_REASONS.includes(task.reasons[0])).length
	return `${date} · ${tasks.value.length} on the radar${stuck ? ` · ${stuck} need a word` : ''}`
})
</script>
