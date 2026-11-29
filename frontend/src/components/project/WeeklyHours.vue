<template>
	<figure class="flex flex-col gap-2">
		<div class="relative flex h-32 items-end gap-0.5" role="img" :aria-label="summary">
			<div
				v-for="week in weeks"
				:key="week.week"
				class="group relative flex h-full flex-1 items-end"
				@mouseenter="hovered = week"
				@mouseleave="hovered = null"
			>
				<span
					:class="['w-full rounded-t-[4px]', value(week) ? 'bg-blue-500 group-hover:bg-blue-600' : 'bg-surface-gray-3']"
					:style="{ height: value(week) ? `${Math.max(3, (value(week) / max) * 100)}%` : '2px' }"
				/>
			</div>
			<div
				v-if="hovered"
				class="pointer-events-none absolute -top-2 left-1/2 -translate-x-1/2 -translate-y-full whitespace-nowrap rounded-4 bg-surface-gray-7 px-2 py-1 text-xs text-ink-white shadow"
			>
				Week of {{ formatDate(hovered.week) }} · {{ label(value(hovered)) }}
			</div>
		</div>
		<figcaption class="flex justify-between text-xs text-ink-gray-5">
			<span>{{ formatDate(weeks[0]?.week) }}</span>
			<span>Peak {{ label(max) }} a week</span>
			<span>This week</span>
		</figcaption>
	</figure>
</template>

<script setup>
import { computed, ref } from 'vue'
import { formatDate } from '@/design/dates'

const props = defineProps({
	weeks: { type: Array, required: true },
	// Which number on each week to draw, and how to say it.
	field: { type: String, default: 'hours' },
	unit: { type: Function, default: (amount) => `${amount}h` },
	title: { type: String, default: 'Hours per week' },
})

const hovered = ref(null)
const value = (week) => week[props.field] || 0
const label = (amount) => props.unit(amount)
const max = computed(() => Math.max(1, ...props.weeks.map(value)))
const summary = computed(() => `${props.title}: ${props.weeks.map((week) => `${formatDate(week.week)} ${label(value(week))}`).join(', ')}`)
</script>
