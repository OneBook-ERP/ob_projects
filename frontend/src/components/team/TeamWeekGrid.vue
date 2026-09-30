<template>
	<div class="min-h-0 min-w-0 flex-1 overflow-auto">
		<table class="w-full min-w-[860px] border-separate border-spacing-0 text-base text-ink-gray-8">
			<thead>
				<tr>
					<th scope="col" class="sticky left-0 top-0 z-20 w-60 border-b border-r border-outline-gray-2 bg-surface-white px-4 py-2 text-left text-sm font-medium text-ink-gray-5">
						Week of {{ formatDate(days[0], { day: 'numeric', month: 'short' }) }}
					</th>
					<th
						v-for="day in days"
						:key="day"
						scope="col"
						:class="['sticky top-0 z-10 border-b border-outline-gray-2 px-2 py-2 text-left text-sm font-medium', day === today ? 'bg-surface-gray-2 text-ink-gray-9' : 'bg-surface-white text-ink-gray-5']"
					>
						{{ formatDate(day, { weekday: 'short', day: 'numeric' }) }}
					</th>
				</tr>
			</thead>
			<tbody>
				<tr v-for="row in rows" :key="row.user">
					<th scope="row" class="sticky left-0 z-10 border-b border-r border-outline-gray-1 bg-surface-white px-4 py-2 text-left font-normal">
						<span class="flex items-center gap-2">
							<Avatar :image="row.user_image || undefined" :label="row.full_name" size="sm" />
							<span class="min-w-0">
								<span class="block truncate text-base font-medium text-ink-gray-9">{{ row.full_name }}</span>
								<span class="block text-sm tabular-nums text-ink-gray-5">{{ formatDuration(row.weekBookedMin) }} booked · {{ row.open_count }} open</span>
							</span>
						</span>
					</th>
					<td v-for="day in days" :key="day" :class="['border-b border-outline-gray-1 p-1.5 align-top', isRestDay(day) && 'bg-surface-gray-1']">
						<button
							type="button"
							class="flex w-full flex-col gap-1.5 rounded-md p-2 text-left transition-colors hover:bg-surface-gray-2 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
							:aria-label="cellLabel(row, day)"
							@click="$emit('pick-day', day)"
						>
							<span class="flex items-baseline justify-between gap-1 tabular-nums">
								<span :class="['text-base font-medium', toneText(row.days[day])]">{{ row.days[day].bookedMin ? formatDuration(row.days[day].bookedMin) : '—' }}</span>
								<span v-if="row.days[day].count" class="text-xs text-ink-gray-5">{{ row.days[day].count }} {{ row.days[day].count === 1 ? 'task' : 'tasks' }}</span>
							</span>
							<span class="h-1.5 overflow-hidden rounded-full bg-surface-gray-3">
								<span :class="['block h-full rounded-full', LOAD_BAR[loadTone(ratio(row.days[day]))]]" :style="{ width: `${Math.min(100, ratio(row.days[day]) * 100)}%` }" />
							</span>
							<span v-if="!isRestDay(day)" class="text-xs text-ink-gray-5">{{ freeLabel(row.days[day]) }}</span>
						</button>
					</td>
				</tr>
			</tbody>
		</table>
	</div>
</template>

<script setup>
import { Avatar } from 'frappe-ui'
import { formatDate, parseDate } from '@/design/dates'
import { LOAD_BAR, formatDuration, loadTone } from '@/design/schedule'

const props = defineProps({
	rows: { type: Array, required: true },
	days: { type: Array, required: true },
	workday: { type: Object, required: true },
	today: { type: String, required: true },
})
defineEmits(['pick-day'])

const capacityMin = () => props.workday.capacity_hours * 60

function ratio(day) {
	return day.bookedMin / capacityMin()
}

function isRestDay(day) {
	return parseDate(day).getDay() === 0
}

function toneText(day) {
	const tone = loadTone(ratio(day))
	return tone === 'red' ? 'text-ink-red-4' : day.bookedMin ? 'text-ink-gray-9' : 'text-ink-gray-4'
}

function freeLabel(day) {
	const free = capacityMin() - day.bookedMin
	return free > 0 ? `${formatDuration(free)} free` : `${formatDuration(-free)} over`
}

function cellLabel(row, day) {
	const data = row.days[day]
	return `${row.full_name}, ${formatDate(day, { weekday: 'long', day: 'numeric', month: 'short' })}: ${formatDuration(data.bookedMin)} booked, ${data.count} tasks. Open day view`
}
</script>
