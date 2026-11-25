<template>
	<AsyncState :status="team.status" :error="team.error" :empty="!people.length" @retry="team.reload">
		<template #empty>
			<EmptyState icon="lucide-users-round" title="Nobody on this team" message="Add people to the team to see their weeks." />
		</template>
		<div class="overflow-x-auto rounded-6 border border-outline-gray-2">
			<table class="w-full min-w-[40rem] text-sm">
				<thead>
					<tr class="text-left text-xs text-ink-gray-5">
						<th class="px-4 py-2 font-medium">Person</th>
						<th class="px-2 py-2 font-medium">Plan</th>
						<th class="px-2 py-2 text-right font-medium">Finished</th>
						<th class="w-48 px-2 py-2 font-medium">Planned of capacity</th>
						<th class="px-4 py-2 text-right font-medium">Booked</th>
					</tr>
				</thead>
				<tbody class="divide-y divide-outline-gray-1">
					<tr
						v-for="person in people"
						:key="person.user"
						class="cursor-pointer text-ink-gray-8 hover:bg-surface-gray-1"
						tabindex="0"
						@click="emit('open', person.user)"
						@keydown.enter="emit('open', person.user)"
					>
						<td class="px-4 py-2.5">
							<span class="flex items-center gap-2.5">
								<UserAvatar :person="person" />
								<span class="truncate font-medium text-ink-gray-9">{{ person.full_name }}</span>
							</span>
						</td>
						<td class="px-2">
							<Chip v-if="!person.has_plan" tone="amber" label="Not planned" />
							<Chip v-else-if="person.reviewed" tone="green" label="Reviewed" />
							<Chip v-else tone="blue" label="Planned" />
						</td>
						<td class="px-2 text-right tabular-nums">{{ person.has_plan ? `${person.completed} of ${person.committed}` : '—' }}</td>
						<td class="px-2">
							<span class="flex items-center gap-2">
								<span class="flex h-1.5 flex-1 overflow-hidden rounded-full bg-surface-gray-3">
									<span :class="person.planned_hours > person.capacity_hours ? 'bg-red-500' : 'bg-green-500'" :style="{ width: `${Math.min(100, load(person))}%` }" />
								</span>
								<span class="w-20 text-right text-xs tabular-nums text-ink-gray-6">{{ person.planned_hours }}h / {{ person.capacity_hours }}h</span>
							</span>
						</td>
						<td class="px-4 text-right tabular-nums">{{ person.booked_hours }}h</td>
					</tr>
				</tbody>
			</table>
		</div>
	</AsyncState>
</template>

<script setup>
import { computed } from 'vue'
import AsyncState from '@/components/ui/AsyncState.vue'
import Chip from '@/components/ui/Chip.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import UserAvatar from '@/components/ui/UserAvatar.vue'
import { useQuery } from '@/composables/useQuery'
import { useTeams } from '@/stores/teams'

const props = defineProps({
	weekStart: { type: String, required: true },
})
const emit = defineEmits(['open'])

const teams = useTeams()
const team = useQuery('ob_projects.api.week_plans.get_team_week', () => ({ team: teams.current, week: props.weekStart }))
const people = computed(() => team.data?.people || [])

function load(person) {
	return person.capacity_hours ? Math.round((person.planned_hours / person.capacity_hours) * 100) : 0
}
</script>
