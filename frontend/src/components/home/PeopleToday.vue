<template>
	<div class="rounded-6 border border-outline-gray-2">
		<header class="flex flex-wrap items-center justify-between gap-2 border-b border-outline-gray-2 px-4 py-3">
			<h3 class="text-base-semibold text-ink-gray-8">People today</h3>
			<span class="text-sm text-ink-gray-5">
				{{ working }} of {{ people.length }} have work booked
				<template v-if="unsubmitted"> · <span class="text-ink-red-7">{{ unsubmitted }} didn't submit their last day</span></template>
			</span>
		</header>

		<EmptyState v-if="!people.length" icon="lucide-users-round" title="Nobody yet" message="People show here once they're on a team or holding a task." />
		<ul v-else class="grid divide-y divide-outline-gray-1 md:grid-cols-2 md:divide-y-0 2xl:grid-cols-3">
			<li v-for="person in sorted" :key="person.user" class="flex items-start gap-3 px-4 py-3 md:border-b md:border-outline-gray-1">
				<UserAvatar :person="person" size="lg" />
				<div class="flex min-w-0 flex-1 flex-col gap-1.5">
					<div class="flex items-center gap-2">
						<span class="min-w-0 flex-1 truncate font-medium text-ink-gray-9">{{ person.full_name }}</span>
						<Chip v-if="person.last_day && !person.last_day.submitted" tone="red" :label="`${formatDate(person.last_day.date)} not submitted`" />
					</div>

					<button
						v-if="person.now_on"
						type="button"
						class="flex min-w-0 items-center gap-1.5 text-left text-sm text-ink-gray-7 hover:text-ink-gray-9 disabled:cursor-default"
						:disabled="!person.now_on.task"
						@click="openTask(person.now_on.task)"
					>
						<span :class="['size-1.5 shrink-0 rounded-full', NOW_STATE[person.now_on.state].dot]" aria-hidden="true" />
						<span class="shrink-0 text-ink-gray-5">{{ NOW_STATE[person.now_on.state].label }}</span>
						<span class="truncate">{{ person.now_on.subject || 'Untitled block' }}</span>
					</button>
					<span v-else class="text-sm text-ink-gray-4">Nothing booked today</span>

					<div class="flex items-center gap-2">
						<span class="flex h-1.5 flex-1 overflow-hidden rounded-full bg-surface-gray-3" :aria-label="`${person.booked_today} of ${person.capacity_hours} hours booked today`">
							<span :class="dayTone(person)" :style="{ width: `${Math.min(100, dayLoad(person))}%` }" />
						</span>
						<span class="text-xs tabular-nums text-ink-gray-6">{{ person.booked_today }}h / {{ person.capacity_hours }}h</span>
					</div>

					<span class="text-xs text-ink-gray-5">
						{{ person.open_tasks }} open
						<template v-if="person.overdue"> · <span class="text-ink-red-7">{{ person.overdue }} overdue</span></template>
						<template v-if="person.teams.length"> · {{ person.teams.join(', ') }}</template>
					</span>
				</div>
			</li>
		</ul>
	</div>
</template>

<script setup>
import { computed } from 'vue'
import Chip from '@/components/ui/Chip.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import UserAvatar from '@/components/ui/UserAvatar.vue'
import { useTaskDrawer } from '@/composables/useTaskDrawer'
import { formatDate } from '@/design/dates'

const props = defineProps({
	people: { type: Array, required: true },
})

const { openTask } = useTaskDrawer()

const NOW_STATE = {
	now: { label: 'Now', dot: 'bg-green-500' },
	next: { label: 'Next', dot: 'bg-blue-500' },
	earlier: { label: 'Last', dot: 'bg-gray-400' },
}

// The ones who need a word first: overdue work, an unsubmitted day, an empty day.
const sorted = computed(() =>
	[...props.people].sort(
		(a, b) =>
			b.overdue - a.overdue ||
			Number(a.last_day?.submitted ?? true) - Number(b.last_day?.submitted ?? true) ||
			a.booked_today - b.booked_today ||
			a.full_name.localeCompare(b.full_name),
	),
)
const working = computed(() => props.people.filter((person) => person.booked_today > 0).length)
const unsubmitted = computed(() => props.people.filter((person) => person.last_day && !person.last_day.submitted).length)

function dayLoad(person) {
	return person.capacity_hours ? Math.round((person.booked_today / person.capacity_hours) * 100) : 0
}

function dayTone(person) {
	const value = dayLoad(person)
	if (value > 100) return 'bg-red-500'
	if (value < 50) return 'bg-amber-500'
	return 'bg-green-500'
}
</script>
