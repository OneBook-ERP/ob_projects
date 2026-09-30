<template>
	<section class="grid gap-3 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]" aria-label="Streaks">
		<!-- Mine -->
		<div class="flex flex-col gap-3 rounded-lg border border-outline-gray-2 p-4">
			<header class="flex items-start gap-3">
				<span :class="['flex size-11 shrink-0 items-center justify-center rounded-full', mine.current ? 'bg-surface-amber-1' : 'bg-surface-gray-2']">
					<Icon :icon="mine.current ? 'flame' : 'circle-dashed'" :class="['size-6', mine.current ? 'text-ink-amber-3' : 'text-ink-gray-4']" />
				</span>
				<div class="min-w-0 flex-1">
					<h2 class="text-base font-semibold text-ink-gray-8">Your streak</h2>
					<p class="text-sm text-ink-gray-5">{{ mineLine }}</p>
				</div>
				<p class="text-3xl font-semibold tabular-nums text-ink-gray-9">
					{{ mine.current }}<span class="text-base font-normal text-ink-gray-5">d</span>
				</p>
			</header>

			<DayDots :days="mine.recent" />

			<div v-if="today" :class="['flex items-start gap-2 rounded-md px-3 py-2 text-sm', todayTone]">
				<Icon :icon="todayIcon" class="mt-0.5 size-4 shrink-0" />
				<span class="min-w-0 flex-1">{{ todayLine }}</span>
				<router-link v-if="!today.submitted" to="/my-day" class="shrink-0 font-medium underline">My Day</router-link>
			</div>

			<MilestoneBar v-if="mine.milestones" :progress="mine.milestones" :current="mine.current" />
			<p v-if="mine.best" class="text-xs text-ink-gray-4">Best run so far: {{ mine.best }} days.</p>
		</div>

		<!-- The team's -->
		<div v-if="team" class="flex flex-col gap-3 rounded-lg border border-outline-gray-2 p-4">
			<header class="flex items-start gap-3">
				<span :class="['flex size-11 shrink-0 items-center justify-center rounded-full', team.current ? 'bg-surface-green-1' : 'bg-surface-gray-2']">
					<Icon :icon="team.current ? 'party-popper' : 'users-round'" :class="['size-6', team.current ? 'text-ink-green-3' : 'text-ink-gray-4']" />
				</span>
				<div class="min-w-0 flex-1">
					<h2 class="text-base font-semibold text-ink-gray-8">{{ team.team }}</h2>
					<p class="text-sm text-ink-gray-5">
						{{ team.current ? `${team.current} days with nobody slipping` : 'A team day counts only when everyone keeps it' }}
					</p>
				</div>
				<p class="text-3xl font-semibold tabular-nums text-ink-gray-9">
					{{ team.current }}<span class="text-base font-normal text-ink-gray-5">d</span>
				</p>
			</header>

			<DayDots :days="team.recent" />
			<MilestoneBar v-if="team.milestones" :progress="team.milestones" :current="team.current" />

			<p v-if="team.at_risk.length" class="flex items-start gap-1.5 text-sm text-ink-red-4">
				<Icon icon="triangle-alert" class="mt-0.5 size-3.5 shrink-0" />
				<span>{{ team.at_risk.join(', ') }} {{ team.at_risk.length === 1 ? 'has' : 'have' }} a streak riding on today's timesheet.</span>
			</p>

			<ul class="flex flex-col divide-y divide-outline-gray-1 border-t border-outline-gray-1 pt-1">
				<li v-for="person in team.members" :key="person.user" class="flex items-center gap-2 py-1.5">
					<UserAvatar :person="person" />
					<span class="min-w-0 flex-1 truncate text-sm text-ink-gray-7">{{ person.full_name }}</span>
					<span v-if="person.overdue_today" class="text-xs text-ink-red-4">{{ person.overdue_today }} overdue</span>
					<Icon
						:icon="person.submitted_today ? 'check' : 'clock'"
						:class="['size-3.5', person.submitted_today ? 'text-ink-green-3' : 'text-ink-gray-4']"
						:title="person.submitted_today ? 'Today is submitted' : 'Today is not submitted yet'"
					/>
					<span :class="['w-12 text-right text-sm font-medium tabular-nums', person.current ? 'text-ink-amber-3' : 'text-ink-gray-4']">
						{{ person.current ? `${person.current}d` : '–' }}
					</span>
				</li>
			</ul>
		</div>

		<div v-else class="flex flex-col justify-center gap-2 rounded-lg border border-dashed border-outline-gray-3 p-4 text-sm text-ink-gray-5">
			<p class="text-base font-medium text-ink-gray-7">No team streak yet</p>
			<p>Join a team and the whole team's run shows here — a day counts only when everyone keeps it.</p>
			<router-link to="/team" class="font-medium text-ink-gray-7 underline">See the teams</router-link>
		</div>
	</section>
</template>

<script setup>
import { computed } from 'vue'
import DayDots from './DayDots.vue'
import Icon from '@/components/Icon.vue'
import MilestoneBar from './MilestoneBar.vue'
import UserAvatar from '@/components/ui/UserAvatar.vue'

const props = defineProps({ data: { type: Object, required: true } })

const mine = computed(() => props.data)
const team = computed(() => props.data.my_team)
const today = computed(() => props.data.today)

const mineLine = computed(() => {
	const days = props.data.working_days_per_week
	if (!props.data.current) return `Submit the day with nothing overdue and it starts counting. ${days} days make a week.`
	if (props.data.current >= days) return 'Every day submitted, nothing overdue.'
	return `${days - props.data.current} more for a kept week.`
})

// Today can't be kept until it is over, so it reads as what is left to do.
const todayLine = computed(() => {
	if (!today.value) return ''
	if (today.value.submitted && !today.value.overdue) return "Today is in. Nothing overdue — that's another day kept."
	if (today.value.submitted) return `Today is submitted, but ${today.value.overdue} ${today.value.overdue === 1 ? 'task is' : 'tasks are'} past their date.`
	if (today.value.overdue) return `Submit today and clear ${today.value.overdue} overdue ${today.value.overdue === 1 ? 'task' : 'tasks'} to keep it.`
	return 'Submit today to keep it.'
})

const todayTone = computed(() => {
	if (!today.value) return 'bg-surface-gray-2 text-ink-gray-6'
	if (today.value.submitted && !today.value.overdue) return 'bg-surface-green-1 text-ink-green-3'
	if (today.value.overdue) return 'bg-surface-red-1 text-ink-red-4'
	return 'bg-surface-amber-1 text-ink-amber-3'
})

const todayIcon = computed(() => {
	if (today.value?.submitted && !today.value?.overdue) return 'check'
	return today.value?.overdue ? 'triangle-alert' : 'clock'
})
</script>
