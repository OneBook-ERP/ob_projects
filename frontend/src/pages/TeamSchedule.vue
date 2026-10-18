<template>
	<div class="flex h-full min-h-0 flex-col">
		<PageHeader :title="title" :subtitle="subtitle">
			<template #controls>
				<Button variant="ghost" icon-left="lucide-users-round" label="Teams" @click="$router.push('/team')" />
				<div class="flex items-center gap-1">
					<Button variant="ghost" icon="lucide-chevron-left" :label="prefs.view === 'day' ? 'Previous day' : 'Previous week'" @click="shift(-1)" />
					<Button :label="isCurrent ? (prefs.view === 'day' ? 'Today' : 'This week') : 'Back to today'" :disabled="isCurrent" @click="goTo(null)" />
					<Button variant="ghost" icon="lucide-chevron-right" :label="prefs.view === 'day' ? 'Next day' : 'Next week'" @click="shift(1)" />
				</div>
				<TabButtons v-model="prefs.view" :options="[{ label: 'Day', value: 'day' }, { label: 'Week', value: 'week' }]" />
				<div class="flex items-center gap-1">
					<div class="w-44">
						<Picker v-model="prefs.project" :options="projectOptions()" placeholder="All projects" />
					</div>
					<Button v-if="prefs.project" variant="ghost" icon="lucide-x" label="Show all projects" @click="prefs.project = null" />
				</div>
				<Dropdown :options="sortOptions">
					<Button :label="`Sort: ${SORTS[prefs.sort]}`" icon-left="lucide-arrow-up-down" />
				</Dropdown>
			</template>
			<template #actions>
				<Button
					class="hidden lg:inline-flex"
					:icon-left="prefs.showBacklog ? 'lucide-panel-right-close' : 'lucide-panel-right'"
					:label="`Backlog${schedule.data ? ` · ${backlogCount}` : ''}`"
					@click="prefs.showBacklog = !prefs.showBacklog"
				/>
			</template>
		</PageHeader>

		<AsyncState :status="schedule.status" :error="schedule.error" :empty="!rows.length" @retry="schedule.reload">
			<template #loading>
				<SkeletonList :rows="6" />
			</template>
			<template #empty>
				<EmptyState icon="lucide-users-round" title="No team members yet" message="People with an active Employee record and login show up here." />
			</template>
			<div class="flex min-h-0 flex-1">
				<TeamDayTimeline v-if="prefs.view === 'day'" :rows="dayRows" :workday="workday" :now-min="nowMin" @slot="openSlot" @move="move" @resize="resizeBlock" @open="openBlock" />
				<TeamWeekGrid v-else :rows="weekRows" :days="days" :workday="workday" :today="today" @pick-day="pickDay" />
				<TeamBacklog v-if="prefs.showBacklog && schedule.data" class="hidden w-80 shrink-0 lg:flex 2xl:w-96" :backlog="schedule.data.backlog" @unschedule="removeBlock" />
			</div>
		</AsyncState>

		<SlotDialog v-model:open="slotOpen" :person="slotPerson" :slot="slotRange" :date="date" :workday="workday" :backlog="schedule.data?.backlog || { unassigned: [], unscheduled: [] }" />
	</div>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { showToast } from '@/utils/toast'
import { useRoute, useRouter } from 'vue-router'
import { Button, Dropdown, TabButtons } from 'frappe-ui'
import SlotDialog from '@/components/team/SlotDialog.vue'
import TeamBacklog from '@/components/team/TeamBacklog.vue'
import TeamDayTimeline from '@/components/team/TeamDayTimeline.vue'
import TeamWeekGrid from '@/components/team/TeamWeekGrid.vue'
import AsyncState from '@/components/ui/AsyncState.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import Picker from '@/components/ui/Picker.vue'
import SkeletonList from '@/components/ui/SkeletonList.vue'
import { call } from '@/api'
import { emitChange, onChange } from '@/realtime'
import { useNow } from '@/composables/useNow'
import { useQuery } from '@/composables/useQuery'
import { useTaskDrawer } from '@/composables/useTaskDrawer'
import { useViewPrefs } from '@/composables/useViewPrefs'
import { addDays, formatDate, toISODateTime } from '@/design/dates'
import { atMinutes, blockSpan, bookedMinutes, clockLabel, formatDuration, freeSlots, laneCount, layoutLanes, minutesOfDay, weekDays } from '@/design/schedule'
import { projectOptions, useMeta } from '@/stores/meta'
import { setTeam, useTeams } from '@/stores/teams'

const SORTS = { name: 'Name', free: 'Most free', busy: 'Most booked' }
const FALLBACK_WORKDAY = { start_hour: 9, end_hour: 18, capacity_hours: 8 }

const route = useRoute()
const router = useRouter()
useMeta()
const teams = useTeams()
const { openTask } = useTaskDrawer()
const { now, today } = useNow()
const prefs = useViewPrefs('team', { view: 'day', sort: 'name', project: null, showBacklog: true })

// The route decides whose schedule this is, and choosing it here keeps every
// other board on the same team. 'all' is deliberately every team at once.
const scope = computed(() => {
	const param = route.params.team
	return !param || param === 'all' ? null : decodeURIComponent(param)
})
watch(scope, (value) => setTeam(value), { immediate: true })
const title = computed(() => teams.teams.find((team) => team.name === scope.value)?.team_name || 'Everyone')

const date = computed(() => route.query.date || today.value)
const days = computed(() => weekDays(date.value))
const range = computed(() => (prefs.view === 'day' ? { start: date.value, end: date.value } : { start: days.value[0], end: days.value[6] }))
const isCurrent = computed(() => (prefs.view === 'day' ? date.value === today.value : days.value.includes(today.value)))

const schedule = useQuery('ob_projects.api.team.get_team_schedule', () => ({
	...range.value,
	project: prefs.project,
	team: scope.value,
}))
onChange('task', () => schedule.reload())

const workday = computed(() => schedule.data?.workday || FALLBACK_WORKDAY)
const capacityMin = computed(() => workday.value.capacity_hours * 60)
const people = computed(() => schedule.data?.people || [])
const rows = computed(() => people.value)
const backlogCount = computed(() => (schedule.data ? schedule.data.backlog.unassigned.length + schedule.data.backlog.unscheduled.length : 0))

const nowMin = computed(() => (prefs.view === 'day' && date.value === today.value ? minutesOfDay(now.value) : null))

function spansOn(person, day) {
	return person.blocks
		.filter((block) => String(block.entry_date) === day)
		.map((block) => ({ block, ...blockSpan(block) }))
}

const dayRows = computed(() => {
	const workStart = workday.value.start_hour * 60
	const workEnd = workday.value.end_hour * 60
	const isToday = date.value === today.value
	const isPast = date.value < today.value
	const prepared = people.value.map((person) => {
		const timed = spansOn(person, date.value)
		const blocks = layoutLanes(timed)
		const notBeforeMin = isPast ? workEnd : isToday ? nowMin.value : 0
		const free = freeSlots(timed, workStart, workEnd, { notBeforeMin })
		const busyNow = isToday && timed.some((span) => span.startMin <= nowMin.value && span.endMin > nowMin.value)
		const inHours = isToday && nowMin.value >= workStart && nowMin.value < workEnd
		return {
			...person,
			blocks,
			lanes: laneCount(blocks),
			free,
			bookedMin: bookedMinutes(timed),
			capacityMin: capacityMin.value,
			freeNow: inHours && !busyNow,
		}
	})
	return sortRows(prepared, (row) => row.bookedMin)
})

const weekRows = computed(() => {
	const prepared = people.value.map((person) => {
		const byDay = {}
		for (const day of days.value) {
			const timed = spansOn(person, day)
			byDay[day] = { bookedMin: bookedMinutes(timed), count: timed.length }
		}
		return { ...person, days: byDay, weekBookedMin: Object.values(byDay).reduce((sum, day) => sum + day.bookedMin, 0) }
	})
	return sortRows(prepared, (row) => row.weekBookedMin)
})

function sortRows(list, load) {
	const byName = (a, b) => a.full_name.localeCompare(b.full_name)
	if (prefs.sort === 'free') return [...list].sort((a, b) => load(a) - load(b) || byName(a, b))
	if (prefs.sort === 'busy') return [...list].sort((a, b) => load(b) - load(a) || byName(a, b))
	return [...list].sort(byName)
}

const sortOptions = computed(() =>
	Object.entries(SORTS).map(([value, label]) => ({
		label,
		icon: prefs.sort === value ? 'lucide-check' : undefined,
		onClick: () => (prefs.sort = value),
	})),
)

const subtitle = computed(() => {
	if (!schedule.loaded) return ''
	const count = `${people.value.length} people`
	if (prefs.view === 'week') {
		const booked = weekRows.value.reduce((sum, row) => sum + row.weekBookedMin, 0)
		return `${count} · week of ${formatDate(days.value[0])} · ${formatDuration(booked)} booked`
	}
	const booked = dayRows.value.reduce((sum, row) => sum + row.bookedMin, 0)
	const freeNow = dayRows.value.filter((row) => row.freeNow).length
	const label = formatDate(date.value, { weekday: 'long', day: 'numeric', month: 'short' })
	return `${label} · ${count} · ${formatDuration(booked)} booked of ${people.value.length * workday.value.capacity_hours}h${date.value === today.value ? ` · ${freeNow} free now` : ''}`
})

function goTo(value) {
	router.replace({ query: { ...route.query, date: value && value !== today.value ? value : undefined } })
}

function shift(step) {
	goTo(addDays(date.value, step * (prefs.view === 'day' ? 1 : 7)))
}

function pickDay(day) {
	prefs.view = 'day'
	goTo(day)
}

const slotOpen = ref(false)
const slotPerson = ref(null)
const slotRange = ref(null)

function openSlot(row, slot) {
	slotPerson.value = row
	slotRange.value = slot
	slotOpen.value = true
}

async function move(drag, row, startMin, endMin) {
	// A drag that ends outside the window, or one the browser started for us on
	// something that isn't work, leaves a payload with nothing to move.
	if (!drag?.block?.name && !drag?.task?.name) {
		showToast({ title: 'Nothing to move there', text: 'Pick the block or the task up again.', icon: 'lucide-circle-alert' })
		return
	}
	if (drag.block?.locked) {
		showToast({
			title: 'That day is submitted',
			text: 'Its hours are on a timesheet. Change them in Desk.',
			icon: 'lucide-circle-alert',
		})
		return
	}

	const slot = { from_time: toISODateTime(atMinutes(date.value, startMin)), to_time: toISODateTime(atMinutes(date.value, endMin)) }
	const what = drag.block?.subject || drag.block?.title || drag.task?.subject || 'The work'
	try {
		if (drag.block) {
			await call('ob_projects.api.blocks.move_block', { name: drag.block.name, ...slot, user: row.user })
		} else {
			await call('ob_projects.api.blocks.create_block', { task: drag.task.name, user: row.user, ...slot })
		}
		emitChange('task', drag.block?.task || drag.task?.name)
		showToast({
			title: moveTitle(drag, row),
			text: `${what} · ${clockLabel(startMin)}–${clockLabel(endMin)}`,
			icon: 'lucide-check',
		})
	} catch (error) {
		showToast({ title: "Couldn't move the work", text: error.message, icon: 'lucide-x', iconClasses: 'text-ink-red-7' })
		schedule.reload()
	}
}

function moveTitle(drag, row) {
	if (drag.block && drag.block.user !== row.user) return `Handed to ${row.full_name}`
	if (drag.block) return `Moved in ${row.full_name}'s day`
	return `Scheduled for ${row.full_name}`
}

async function resizeBlock(block, startMin, endMin) {
	try {
		await call('ob_projects.api.blocks.move_block', {
			name: block.name,
			from_time: toISODateTime(atMinutes(date.value, startMin)),
			to_time: toISODateTime(atMinutes(date.value, endMin)),
		})
		emitChange('task', block.task)
	} catch (error) {
		showToast({ title: "Couldn't resize the block", text: error.message, icon: 'lucide-x', iconClasses: 'text-ink-red-7' })
		schedule.reload()
	}
}

function openBlock(block) {
	if (block.task) return openTask(block.task)
	showToast({ title: block.title, text: `${block.activity_type || 'Own time'} · ${block.person?.full_name || ''}`, icon: 'lucide-timer' })
}

async function removeBlock(block) {
	try {
		await call('ob_projects.api.blocks.delete_block', { name: block.name })
		emitChange('task', block.task)
		showToast({ title: 'Back in the backlog', text: block.subject || block.title, icon: 'lucide-check' })
	} catch (error) {
		showToast({ title: "Couldn't take it off the timeline", text: error.message, icon: 'lucide-x', iconClasses: 'text-ink-red-7' })
		schedule.reload()
	}
}
</script>
