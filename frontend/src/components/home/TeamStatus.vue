<template>
	<div class="rounded-6 border border-outline-gray-2">
		<header class="flex items-center justify-between border-b border-outline-gray-2 px-4 py-3">
			<h3 class="text-base-semibold text-ink-gray-8">Team status</h3>
			<router-link to="/team" class="text-sm text-ink-gray-5 hover:text-ink-gray-8">All teams →</router-link>
		</header>

		<EmptyState v-if="!teams.length" icon="lucide-users-round" title="No teams yet" message="Make a team to see how its work is going." />
		<div v-else class="overflow-x-auto">
			<table class="w-full min-w-[44rem] text-sm">
				<thead>
					<tr class="text-left text-xs text-ink-gray-5">
						<th class="px-4 py-2 font-medium">Team</th>
						<th class="px-2 py-2 text-right font-medium">In hand</th>
						<th class="px-2 py-2 text-right font-medium">Overdue</th>
						<th class="px-2 py-2 text-right font-medium">Due this week</th>
						<th class="px-2 py-2 text-right font-medium">With client</th>
						<th class="px-2 py-2 text-right font-medium">Closed</th>
						<th class="w-40 px-2 py-2 font-medium">Booked this week</th>
						<th class="px-4 py-2 font-medium">Days</th>
					</tr>
				</thead>
				<tbody class="divide-y divide-outline-gray-1">
					<tr
						v-for="team in teams"
						:key="team.name"
						class="cursor-pointer text-ink-gray-8 hover:bg-surface-gray-1"
						tabindex="0"
						@click="open(team.name)"
						@keydown.enter="open(team.name)"
					>
						<td class="px-4 py-2.5">
							<span class="block truncate font-medium text-ink-gray-9">{{ team.team_name }}</span>
							<span class="text-xs text-ink-gray-5">{{ team.stats.people }} {{ team.stats.people === 1 ? 'person' : 'people' }} · {{ team.stats.projects }} projects</span>
						</td>
						<td class="px-2 text-right tabular-nums">{{ team.stats.open_tasks }}</td>
						<td :class="['px-2 text-right tabular-nums', team.stats.overdue ? 'font-medium text-ink-red-7' : '']">{{ team.stats.overdue }}</td>
						<td class="px-2 text-right tabular-nums">{{ team.stats.due_this_week }}</td>
						<td class="px-2 text-right tabular-nums">{{ team.stats.waiting_on_client }}</td>
						<td :class="['px-2 text-right tabular-nums', team.stats.closed_this_week ? 'text-ink-green-5' : '']">{{ team.stats.closed_this_week }}</td>
						<td class="px-2">
							<span class="flex items-center gap-2">
								<span class="flex h-1.5 flex-1 overflow-hidden rounded-full bg-surface-gray-3" :aria-label="`${load(team)}% of this week's capacity booked`">
									<span :class="loadTone(team)" :style="{ width: `${Math.min(100, load(team))}%` }" />
								</span>
								<span class="w-10 text-right text-xs tabular-nums text-ink-gray-6">{{ load(team) }}%</span>
							</span>
						</td>
						<td class="px-4">
							<span class="flex flex-wrap items-center gap-1">
								<Chip v-if="team.streak" tone="amber" icon="lucide-flame" :label="`${team.streak}-day streak`" />
								<Chip v-if="team.at_risk" tone="red" :label="`${team.at_risk} to submit`" />
								<span v-if="!team.streak && !team.at_risk" class="text-xs text-ink-gray-4">—</span>
							</span>
						</td>
					</tr>
				</tbody>
			</table>
		</div>

		<router-link
			v-if="unassigned.tasks || unassigned.projects"
			to="/team/all"
			class="flex items-center gap-2 border-t border-outline-gray-2 px-4 py-2.5 text-sm text-ink-amber-5 hover:bg-surface-amber-1"
		>
			<Icon icon="lucide-circle-alert" class="size-4 shrink-0" />
			{{ unassigned.tasks }} tasks and {{ unassigned.projects }} open projects are on no team.
		</router-link>
	</div>
</template>

<script setup>
import { useRouter } from 'vue-router'
import { Icon } from 'frappe-ui'
import Chip from '@/components/ui/Chip.vue'
import EmptyState from '@/components/ui/EmptyState.vue'

defineProps({
	teams: { type: Array, required: true },
	unassigned: { type: Object, default: () => ({}) },
})

const router = useRouter()

function open(team) {
	router.push(`/team/${encodeURIComponent(team)}`)
}

function load(team) {
	const { booked_hours: booked, capacity_hours: capacity } = team.stats
	return capacity ? Math.round((booked / capacity) * 100) : 0
}

// Under half the week booked is quiet; past the capacity is overloaded.
function loadTone(team) {
	const value = load(team)
	if (value > 100) return 'bg-red-500'
	if (value < 50) return 'bg-amber-500'
	return 'bg-green-500'
}
</script>
