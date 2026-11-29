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
					:class="['w-full rounded-t-[4px]', week.hours ? 'bg-blue-500 group-hover:bg-blue-600' : 'bg-surface-gray-3']"
					:style="{ height: week.hours ? `${Math.max(3, (week.hours / max) * 100)}%` : '2px' }"
				/>
			</div>
			<div
				v-if="hovered"
				class="pointer-events-none absolute -top-2 left-1/2 -translate-x-1/2 -translate-y-full whitespace-nowrap rounded-4 bg-surface-gray-7 px-2 py-1 text-xs text-ink-white shadow"
			>
				Week of {{ formatDate(hovered.week) }} · {{ hovered.hours }}h
			</div>
		</div>
		<figcaption class="flex justify-between text-xs text-ink-gray-5">
			<span>{{ formatDate(weeks[0]?.week) }}</span>
			<span>Peak {{ max }}h a week</span>
			<span>This week</span>
		</figcaption>
	</figure>
</template>

<script setup>
import { computed, ref } from 'vue'
import { formatDate } from '@/design/dates'

const props = defineProps({ weeks: { type: Array, required: true } })

const hovered = ref(null)
const max = computed(() => Math.max(1, ...props.weeks.map((week) => week.hours)))
const summary = computed(() => `Hours per week: ${props.weeks.map((week) => `${formatDate(week.week)} ${week.hours}h`).join(', ')}`)
</script>
