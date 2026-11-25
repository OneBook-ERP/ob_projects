<template>
	<div class="flex h-full min-h-0 flex-col">
		<PageHeader title="Attendance" :subtitle="subtitle">
			<template #controls>
				<TabButtons v-model="view" :options="VIEWS" />
				<TeamScopeChip />
				<div class="flex items-center gap-1">
					<Button variant="ghost" icon="lucide-chevron-left" :label="`Previous ${view}`" @click="shift(-1)" />
					<Button :label="isCurrent ? CURRENT[view] : `Back to ${CURRENT[view].toLowerCase()}`" :disabled="isCurrent" @click="goTo(null)" />
					<Button variant="ghost" icon="lucide-chevron-right" :label="`Next ${view}`" :disabled="isCurrent" @click="shift(1)" />
				</div>
			</template>
		</PageHeader>

		<div v-if="view !== 'day'" class="min-h-0 flex-1 overflow-auto">
			<AsyncState :status="range.status" :error="range.error" :empty="!range.data?.people.length" @retry="range.reload">
				<template #empty>
					<EmptyState icon="lucide-user-check" title="Nobody here" message="No active employees in this team." />
				</template>
				<div class="mx-auto px-4 py-5 sm:px-6">
					<AttendanceGrid v-if="range.data" :grid="range.data" />
				</div>
			</AsyncState>
		</div>

		<div v-else class="min-h-0 flex-1 overflow-auto">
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
import { Button, TabButtons } from 'frappe-ui'
import AttendanceGrid from '@/components/attendance/AttendanceGrid.vue'
import TeamScopeChip from '@/components/shell/TeamScopeChip.vue'
import AsyncState from '@/components/ui/AsyncState.vue'
import Chip from '@/components/ui/Chip.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import StatTile from '@/components/ui/StatTile.vue'
import UserAvatar from '@/components/ui/UserAvatar.vue'
import { useQuery } from '@/composables/useQuery'
import { addDays, formatDate, formatTime, toISODate, todayISO } from '@/design/dates'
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

const VIEWS = [
	{ label: 'Day', value: 'day' },
	{ label: 'Week', value: 'week' },
	{ label: 'Month', value: 'month' },
]
const CURRENT = { day: 'Today', week: 'This week', month: 'This month' }

const route = useRoute()
const router = useRouter()
const teams = useTeams()
const today = ref(todayISO())
const date = computed(() => route.query.date || today.value)
const view = computed({
	get: () => route.query.view || 'day',
	set: (value) => router.replace({ query: { ...route.query, view: value === 'day' ? undefined : value } }),
})
const isToday = computed(() => date.value === today.value)

// The week runs Monday to Sunday, so its holidays show; the month is the calendar month.
const span = computed(() => spanOf(view.value, date.value))
const isCurrent = computed(() => {
	const current = spanOf(view.value, today.value)
	return current.start === span.value.start
})

const board = useQuery('ob_projects.api.attendance.get_attendance', () => ({ date: date.value, team: teams.current }), {
	enabled: () => view.value === 'day',
})
const range = useQuery(
	'ob_projects.api.attendance.get_attendance_range',
	() => ({ start: span.value.start, end: span.value.end, team: teams.current }),
	{ enabled: () => view.value !== 'day' },
)
const rows = computed(() => board.data?.rows || [])
const counts = computed(() => board.data?.counts || {})

const subtitle = computed(() => {
	const long = { weekday: 'long', day: 'numeric', month: 'short' }
	if (view.value === 'month') return formatDate(span.value.start, { month: 'long', year: 'numeric' })
	if (view.value === 'week') return `${formatDate(span.value.start)} – ${formatDate(span.value.end)}`
	return isToday.value ? `Today, ${formatDate(date.value, long)}` : formatDate(date.value, long)
})

function spanOf(kind, iso) {
	if (kind === 'week') {
		const start = addDays(iso, -((new Date(`${iso}T00:00:00`).getDay() + 6) % 7))
		return { start, end: addDays(start, 6) }
	}
	if (kind === 'month') {
		const start = `${iso.slice(0, 7)}-01`
		const next = new Date(`${start}T00:00:00`)
		next.setMonth(next.getMonth() + 1)
		return { start, end: addDays(toISODate(next), -1) }
	}
	return { start: iso, end: iso }
}

function goTo(value) {
	router.replace({ query: { ...route.query, date: value || undefined } })
}

function shift(step) {
	let next
	if (view.value === 'day') next = addDays(date.value, step)
	else if (view.value === 'week') next = addDays(span.value.start, step * 7)
	else {
		const moved = new Date(`${span.value.start}T00:00:00`)
		moved.setMonth(moved.getMonth() + step)
		next = toISODate(moved)
	}
	goTo(spanOf(view.value, next).start === spanOf(view.value, today.value).start ? null : next)
}
</script>
