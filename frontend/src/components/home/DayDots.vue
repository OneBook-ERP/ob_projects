<template>
	<ol class="flex items-center gap-1" :aria-label="summary">
		<li v-for="(day, index) in days" :key="day.date" class="flex flex-col items-center gap-1">
			<Tooltip :text="label(day, index)">
				<span
					:class="[
						'flex size-6 items-center justify-center rounded-md text-2xs font-semibold',
						index === days.length - 1 && 'ring-2 ring-outline-gray-3',
						tone(day, index),
					]"
				>
					{{ weekday(day.date) }}
				</span>
			</Tooltip>
		</li>
	</ol>
</template>

<script setup>
import { computed } from 'vue'
import { Tooltip } from 'frappe-ui'
import { formatDate } from '@/design/dates'

const props = defineProps({ days: { type: Array, default: () => [] } })

const summary = computed(() => {
	const kept = props.days.filter((day) => day.kept).length
	return `${kept} of the last ${props.days.length} days kept`
})

// The last dot is today, which is still in play: it shows what has happened so
// far rather than a verdict.
function isToday(index) {
	return index === props.days.length - 1
}

function tone(day, index) {
	if (day.kept) return 'bg-green-500 text-white'
	if (isToday(index)) return day.submitted ? 'bg-surface-amber-1 text-ink-amber-3' : 'bg-surface-gray-2 text-ink-gray-5'
	if (day.overdue) return 'bg-surface-red-1 text-ink-red-4'
	return 'bg-surface-gray-3 text-ink-gray-5'
}

function weekday(date) {
	return new Date(date).toLocaleDateString(undefined, { weekday: 'narrow' })
}

function label(day, index) {
	const parts = [formatDate(day.date)]
	if (isToday(index)) parts.push('today')
	parts.push(day.submitted ? 'submitted' : 'not submitted')
	if (day.overdue) parts.push(`${day.overdue} overdue`)
	if (day.missing?.length) parts.push(`${day.missing.length} people short`)
	return parts.join(' · ')
}
</script>
