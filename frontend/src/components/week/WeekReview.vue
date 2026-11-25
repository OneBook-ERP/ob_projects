<template>
	<div class="flex flex-col gap-5">
		<p v-if="!week.closed" class="rounded-5 border border-outline-blue-2 bg-surface-blue-1 px-3 py-2 text-sm text-ink-blue-5">
			The week runs to {{ formatDate(week.week_end, { weekday: 'long', day: 'numeric', month: 'short' }) }}. This is how it stands so far.
		</p>

		<section aria-label="Week totals" class="grid grid-cols-2 gap-3 sm:grid-cols-4">
			<StatTile label="Finished" :value="`${totals.completed} of ${totals.committed}`" :tone="totals.committed && totals.completed === totals.committed ? 'green' : 'gray'" hint="Committed tasks done by week's end" />
			<StatTile label="Hours on the plan" :value="`${totals.booked_planned_hours}h`" :hint="`${totals.planned_hours}h planned`" />
			<StatTile label="Unplanned work" :value="`${totals.booked_unplanned_hours}h`" :tone="totals.booked_unplanned_hours > totals.booked_planned_hours ? 'amber' : 'gray'" hint="Tasks that came up midweek" />
			<StatTile label="Other time" :value="`${totals.other_hours}h`" hint="Calls, meetings, anything without a task" />
		</section>

		<section aria-labelledby="review-committed" class="rounded-6 border border-outline-gray-2">
			<h2 id="review-committed" class="border-b border-outline-gray-2 px-4 py-3 text-base-semibold text-ink-gray-8">What was committed</h2>
			<EmptyState v-if="!review.items.length" icon="lucide-calendar-range" title="No plan this week" message="Nothing was committed, so there is nothing to set the week against." />
			<ReviewRows v-else :rows="review.items" show-planned />
		</section>

		<section v-if="review.unplanned.length" aria-labelledby="review-unplanned" class="rounded-6 border border-outline-gray-2">
			<h2 id="review-unplanned" class="border-b border-outline-gray-2 px-4 py-3 text-base-semibold text-ink-gray-8">Came up during the week</h2>
			<ReviewRows :rows="review.unplanned" />
		</section>

		<section class="flex flex-col gap-2">
			<FormControl v-model="note" type="textarea" label="Review note" :rows="3" placeholder="What went well, what got in the way" :disabled="!week.plan" />
			<div class="flex flex-wrap items-center gap-2">
				<Button variant="solid" label="Save review" :loading="saving" :disabled="!week.plan || note === (week.plan?.review_note || '')" @click="emit('review', note)" />
				<Button v-if="unfinished" icon-left="lucide-arrow-right" :label="`Carry ${unfinished} unfinished to next week`" :loading="saving" @click="emit('carry')" />
				<span v-if="week.plan?.reviewed_on" class="text-sm text-ink-gray-5">Reviewed {{ formatDate(week.plan.reviewed_on) }}</span>
			</div>
		</section>
	</div>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { Button, FormControl } from 'frappe-ui'
import EmptyState from '@/components/ui/EmptyState.vue'
import StatTile from '@/components/ui/StatTile.vue'
import ReviewRows from '@/components/week/ReviewRows.vue'
import { formatDate } from '@/design/dates'

const props = defineProps({
	week: { type: Object, required: true },
	saving: { type: Boolean, default: false },
})
const emit = defineEmits(['review', 'carry'])

const review = computed(() => props.week.review)
const totals = computed(() => review.value.totals)
const unfinished = computed(() => review.value.items.filter((row) => !row.done).length)
const note = ref('')
watch(
	() => props.week,
	(week) => (note.value = week.plan?.review_note || ''),
	{ immediate: true },
)
</script>
