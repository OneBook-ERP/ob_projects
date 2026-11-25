<template>
	<div class="flex h-full min-h-0 flex-col">
		<PageHeader title="Attendance" :subtitle="subtitle">
			<template #controls>
				<TeamScopeChip />
				<div class="flex items-center gap-1">
					<Button variant="ghost" icon="lucide-chevron-left" label="Previous day" @click="shift(-1)" />
					<Button :label="isToday ? 'Today' : 'Back to today'" :disabled="isToday" @click="goTo(null)" />
					<Button variant="ghost" icon="lucide-chevron-right" label="Next day" :disabled="isToday" @click="shift(1)" />
				</div>
			</template>
		</PageHeader>

		<div class="min-h-0 flex-1 overflow-auto">
			<AsyncState :status="board.status" :error="board.error" :empty="!rows.length" @retry="board.reload">
				<template #empty>
					<EmptyState icon="lucide-user-check" title="Nobody here" message="No active employees in this team." />
				</template>
				<div class="mx-auto flex max-w-5xl 2xl:max-w-6xl flex-col gap-5 px-4 py-5 sm:px-6">
					<section aria-label="Totals" class="grid grid-cols-2 gap-3 sm:grid-cols-5">
						<StatTile label="Present" :value="counts.present" tone="green" />
						<StatTile :label="isToday ? 'Not in yet' : 'Absent'" :value="counts.absent" :tone="counts.absent ? 'red' : 'gray'" />
						<StatTile label="On leave" :value="counts.on_leave" />
						<StatTile label="Not checked out" :value="counts.not_checked_out" :tone="counts.not_checked_out ? 'amber' : 'gray'" />
						<StatTile label="Holiday" :value="counts.holiday" />
					</section>

					<div class="overflow-x-auto rounded-6 border border-outline-gray-2">
						<table class="w-full min-w-[36rem] text-sm">
							<thead>
								<tr class="text-left text-xs text-ink-gray-5">
									<th class="px-4 py-2 font-medium">Person</th>
									<th class="px-2 py-2 font-medium">Status</th>
									<th class="px-2 py-2 font-medium">In</th>
									<th class="px-2 py-2 font-medium">Out</th>
									<th class="px-4 py-2 text-right font-medium">Hours</th>
								</tr>
							</thead>
							<tbody class="divide-y divide-outline-gray-1">
								<tr v-for="row in rows" :key="row.employee" class="text-ink-gray-8">
									<td class="px-4 py-2.5">
										<span class="flex items-center gap-2.5">
											<UserAvatar :person="{ full_name: row.employee_name, user_image: row.image }" />
											<span class="truncate font-medium text-ink-gray-9">{{ row.employee_name }}</span>
										</span>
									</td>
									<td class="px-2">
										<span class="flex flex-wrap items-center gap-1">
											<Chip :tone="STATUS[row.status].tone" :label="STATUS[row.status].label" :title="STATUS[row.status].hint" />
											<Chip v-if="row.leave_type" :label="row.half_day ? `Half day · ${row.leave_type}` : row.leave_type" />
										</span>
									</td>
									<td class="px-2 tabular-nums">{{ formatTime(row.first_in) || '—' }}</td>
									<td class="px-2 tabular-nums">{{ formatTime(row.last_out) || '—' }}</td>
									<td class="px-4 text-right tabular-nums">{{ row.hours == null ? '—' : `${row.hours}h` }}</td>
								</tr>
							</tbody>
						</table>
					</div>
					<p class="text-xs text-ink-gray-5">From Frappe HR: check-ins, approved leave and each person's holiday list.</p>
				</div>
			</AsyncState>
		</div>
	</div>
</template>

<script setup>
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Button } from 'frappe-ui'
import TeamScopeChip from '@/components/shell/TeamScopeChip.vue'
import AsyncState from '@/components/ui/AsyncState.vue'
import Chip from '@/components/ui/Chip.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import StatTile from '@/components/ui/StatTile.vue'
import UserAvatar from '@/components/ui/UserAvatar.vue'
import { useQuery } from '@/composables/useQuery'
import { addDays, formatDate, formatTime, todayISO } from '@/design/dates'
import { useTeams } from '@/stores/teams'

const STATUS = {
	not_in: { label: 'Not in yet', tone: 'red', hint: 'No check-in today so far' },
	absent: { label: 'Absent', tone: 'red', hint: 'No check-in, no leave, not a holiday' },
	not_checked_out: { label: 'Not checked out', tone: 'amber', hint: 'Checked in and never checked out' },
	in: { label: 'In', tone: 'green', hint: 'Checked in, still here' },
	present: { label: 'Present', tone: 'green', hint: 'Checked in and out' },
	on_leave: { label: 'On leave', tone: 'blue', hint: 'Approved leave' },
	holiday: { label: 'Holiday', tone: 'gray', hint: 'Off on their holiday list' },
}

const route = useRoute()
const router = useRouter()
const teams = useTeams()
const today = ref(todayISO())
const date = computed(() => route.query.date || today.value)
const isToday = computed(() => date.value === today.value)

const board = useQuery('ob_projects.api.attendance.get_attendance', () => ({ date: date.value, team: teams.current }))
const rows = computed(() => board.data?.rows || [])
const counts = computed(() => board.data?.counts || {})

const subtitle = computed(() =>
	isToday.value ? `Today, ${formatDate(date.value, { weekday: 'long', day: 'numeric', month: 'short' })}` : formatDate(date.value, { weekday: 'long', day: 'numeric', month: 'short' }),
)

function goTo(value) {
	router.replace({ query: { ...route.query, date: value || undefined } })
}

function shift(days) {
	const next = addDays(date.value, days)
	goTo(next === today.value ? null : next)
}
</script>
