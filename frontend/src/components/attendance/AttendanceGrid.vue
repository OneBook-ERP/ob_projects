<template>
	<div class="flex flex-col gap-3">
		<div class="overflow-x-auto rounded-6 border border-outline-gray-2">
			<table class="w-full text-sm">
				<thead>
					<tr class="text-xs text-ink-gray-5">
						<th class="sticky left-0 z-10 min-w-44 bg-surface-base px-3 py-2 text-left font-medium">Person</th>
						<th v-for="day in grid.days" :key="day" :class="['min-w-8 px-0.5 py-1 text-center font-medium', day === today ? 'text-ink-gray-9' : '']">
							<span class="block">{{ weekday(day) }}</span>
							<span class="block tabular-nums">{{ dayNumber(day) }}</span>
						</th>
						<th v-for="column in TOTALS" :key="column.key" class="px-2 py-2 text-right font-medium" :title="column.title">{{ column.label }}</th>
					</tr>
				</thead>
				<tbody class="divide-y divide-outline-gray-1">
					<tr v-for="person in grid.people" :key="person.employee" class="text-ink-gray-8">
						<td class="sticky left-0 z-10 bg-surface-base px-3 py-1.5">
							<span class="flex items-center gap-2">
								<UserAvatar :person="{ full_name: person.employee_name, user_image: person.image }" />
								<span class="truncate font-medium text-ink-gray-9">{{ person.employee_name }}</span>
							</span>
						</td>
						<td v-for="day in grid.days" :key="day" class="px-0.5 py-1 text-center">
							<span
								:class="['inline-flex size-6 items-center justify-center rounded-4 text-xs font-medium', MARK[person.days[day].status].classes]"
								:title="cellTitle(person, day)"
							>
								{{ person.days[day].half_day ? '½' : MARK[person.days[day].status].letter }}
							</span>
						</td>
						<td v-for="column in TOTALS" :key="column.key" :class="['px-2 text-right tabular-nums', column.tone(person.totals[column.key])]">
							{{ column.key === 'hours' ? `${person.totals.hours}h` : person.totals[column.key] }}
						</td>
					</tr>
				</tbody>
			</table>
		</div>

		<ul class="flex flex-wrap gap-x-4 gap-y-1.5 text-xs text-ink-gray-6" aria-label="Key">
			<li v-for="key in LEGEND" :key="key" class="flex items-center gap-1.5">
				<span :class="['inline-flex size-5 items-center justify-center rounded-4 font-medium', MARK[key].classes]">{{ MARK[key].letter }}</span>
				{{ MARK[key].label }}
			</li>
			<li class="flex items-center gap-1.5">
				<span :class="['inline-flex size-5 items-center justify-center rounded-4 font-medium', MARK.on_leave.classes]">½</span>
				Half-day leave
			</li>
		</ul>
	</div>
</template>

<script setup>
import UserAvatar from '@/components/ui/UserAvatar.vue'
import { formatTime, todayISO } from '@/design/dates'

defineProps({
	grid: { type: Object, required: true },
})

const today = todayISO()

const MARK = {
	present: { letter: 'P', label: 'Present', classes: 'bg-surface-green-2 text-ink-green-5' },
	in: { letter: 'P', label: 'In now', classes: 'bg-surface-green-2 text-ink-green-5' },
	not_checked_out: { letter: 'N', label: 'Not checked out', classes: 'bg-surface-amber-2 text-ink-amber-5' },
	absent: { letter: 'A', label: 'Absent', classes: 'bg-surface-red-2 text-ink-red-7' },
	not_in: { letter: 'A', label: 'Not in yet', classes: 'bg-surface-red-2 text-ink-red-7' },
	on_leave: { letter: 'L', label: 'On leave', classes: 'bg-surface-blue-2 text-ink-blue-5' },
	holiday: { letter: 'H', label: 'Holiday', classes: 'bg-surface-gray-2 text-ink-gray-5' },
	upcoming: { letter: '', label: 'To come', classes: '' },
}
const LEGEND = ['present', 'not_checked_out', 'absent', 'on_leave', 'holiday']

const quiet = () => ''
const TOTALS = [
	{ key: 'present', label: 'Present', title: 'Days checked in', tone: quiet },
	{ key: 'absent', label: 'Absent', title: 'Working days with no check-in, leave or holiday', tone: (n) => (n ? 'text-ink-red-7' : '') },
	{ key: 'on_leave', label: 'Leave', title: 'Days on approved leave; a half day counts as half', tone: quiet },
	{ key: 'not_checked_out', label: 'No out', title: 'Days checked in but never checked out', tone: (n) => (n ? 'text-ink-amber-5' : '') },
	{ key: 'hours', label: 'Hours', title: 'Between first in and last out, on days that were closed', tone: quiet },
]

function weekday(iso) {
	return new Date(`${iso}T00:00:00`).toLocaleDateString(undefined, { weekday: 'narrow' })
}

function dayNumber(iso) {
	return Number(iso.slice(8, 10))
}

function cellTitle(person, day) {
	const cell = person.days[day]
	const parts = [MARK[cell.status].label]
	if (cell.leave_type) parts.push(cell.half_day ? `Half day · ${cell.leave_type}` : cell.leave_type)
	if (cell.first_in) parts.push(`In ${formatTime(cell.first_in)}`)
	if (cell.last_out) parts.push(`Out ${formatTime(cell.last_out)}`)
	if (cell.hours) parts.push(`${cell.hours}h`)
	return `${person.employee_name}, ${day}: ${parts.join(' · ')}`
}
</script>
