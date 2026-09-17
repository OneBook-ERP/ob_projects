<template>
	<div class="flex h-full min-h-0 flex-col">
		<PageHeader title="Team" :subtitle="subtitle">
			<template #controls>
				<div class="flex items-center gap-1">
					<Button variant="ghost" icon="chevron-left" :label="prefs.view === 'day' ? 'Previous day' : 'Previous week'" @click="shift(-1)" />
					<Button :label="isCurrent ? (prefs.view === 'day' ? 'Today' : 'This week') : 'Back to today'" :disabled="isCurrent" @click="goTo(null)" />
					<Button variant="ghost" icon="chevron-right" :label="prefs.view === 'day' ? 'Next day' : 'Next week'" @click="shift(1)" />
				</div>
				<TabButtons v-model="prefs.view" :buttons="[{ label: 'Day', value: 'day' }, { label: 'Week', value: 'week' }]" />
				<div class="flex items-center gap-1">
					<div class="w-44">
						<Picker v-model="prefs.project" :options="projectOptions()" placeholder="All projects" />
					</div>
					<Button v-if="prefs.project" variant="ghost" icon="x" label="Show all projects" @click="prefs.project = null" />
				</div>
				<Dropdown :options="sortOptions">
					<Button :label="`Sort: ${SORTS[prefs.sort]}`" icon-left="lucide-arrow-up-down" />
				</Dropdown>
			</template>
			<template #actions>
				<Button
					class="hidden lg:inline-flex"
					:icon-left="prefs.showBacklog ? 'panel-right-close' : 'panel-right'"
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
				<EmptyState icon="users-round" title="No team members yet" message="People with an active Employee record and login show up here." />
			</template>
			<div class="flex min-h-0 flex-1">
				<TeamDayTimeline v-if="prefs.view === 'day'" :rows="dayRows" :workday="workday" :now-min="nowMin" @slot="openSlot" @move="move" @resize="resizeBlock" />
				<TeamWeekGrid v-else :rows="weekRows" :days="days" :workday="workday" :today="today" @pick-day="pickDay" />
				<TeamBacklog v-if="prefs.showBacklog && schedule.data" class="hidden w-80 shrink-0 lg:flex 2xl:w-96" :backlog="schedule.data.backlog" @unschedule="unschedule" />
			</div>
		</AsyncState>

		<SlotDialog v-model:open="slotOpen" :person="slotPerson" :slot="slotRange" :date="date" :workday="workday" :backlog="schedule.data?.backlog || { unassigned: [], unscheduled: [] }" />
	</div>
</template>

<script setup>
import { computed, ref } from 'vue'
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
import { callForTask } from '@/api'
import { emitChange, onChange } from '@/realtime'
import { useNow } from '@/composables/useNow'
import { useQuery } from '@/composables/useQuery'
import { useViewPrefs } from '@/composables/useViewPrefs'
import { addDays, formatDate, toISODateTime } from '@/design/dates'
import { atMinutes, bookedMinutes, clockLabel, formatDuration, freeSlots, laneCount, layoutLanes, minutesOfDay, taskSpan, weekDays } from '@/design/schedule'
import { projectOptions, useMeta } from '@/stores/meta'

const SORTS = { name: 'Name', free: 'Most free', busy: 'Most booked' }
const FALLBACK_WORKDAY = { start_hour: 9, end_hour: 18, capacity_hours: 8 }

const route = useRoute()
const router = useRouter()
useMeta()
const { now, today } = useNow()
const prefs = useViewPrefs('team', { view: 'day', sort: 'name', project: null, showBacklog: true })

const date = computed(() => route.query.date || today.value)
const days = computed(() => weekDays(date.value))
const range = computed(() => (prefs.view === 'day' ? { start: date.value, end: date.value } : { start: days.value[0], end: days.value[6] }))
const isCurrent = computed(() => (prefs.view === 'day' ? date.value === today.value : days.value.includes(today.value)))

const schedule = useQuery('ob_projects.api.team.get_team_schedule', () => ({ ...range.value, project: prefs.project }))
onChange('task', () => schedule.reload())

const workday = computed(() => schedule.data?.workday || FALLBACK_WORKDAY)
const capacityMin = computed(() => workday.value.capacity_hours * 60)
const people = computed(() => schedule.data?.people || [])
const rows = computed(() => people.value)
const backlogCount = computed(() => (schedule.data ? schedule.data.backlog.unassigned.length + schedule.data.backlog.unscheduled.length : 0))

const nowMin = computed(() => (prefs.view === 'day' && date.value === today.value ? minutesOfDay(now.value) : null))

function spansOn(person, day) {
	return person.tasks
		.filter((task) => String(task.planned_date) === day)
		.map((task) => ({ task, span: taskSpan(task) }))
}

const dayRows = computed(() => {
	const workStart = workday.value.start_hour * 60
	const workEnd = workday.value.end_hour * 60
	const isToday = date.value === today.value
	const isPast = date.value < today.value
	const prepared = people.value.map((person) => {
		const entries = spansOn(person, date.value)
		const timed = entries.filter((entry) => entry.span).map((entry) => ({ task: entry.task, ...entry.span }))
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
			untimed: entries.filter((entry) => !entry.span).map((entry) => entry.task),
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
			const entries = spansOn(person, day)
			byDay[day] = {
				bookedMin: bookedMinutes(entries.filter((entry) => entry.span).map((entry) => entry.span)),
				count: entries.length,
			}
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
		icon: prefs.sort === value ? 'check' : undefined,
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

async function move(task, row, startMin, endMin, fromUser = null) {
	const current = fromUser || (task.assignees?.length === 1 ? task.assignees[0].user : null)
	const unchanged = current === row.user && task.planned_start && minutesOfDay(new Date(String(task.planned_start).replace(' ', 'T'))) === startMin && String(task.planned_date) === date.value
	if (unchanged) return
	const start = atMinutes(date.value, startMin)
	const end = atMinutes(date.value, endMin)
	try {
		await callForTask(task.name, 'ob_projects.api.tasks.assign_and_schedule', {
			task_name: task.name,
			assignee: row.user,
			from_user: fromUser,
			// From the backlog: the people already on the task stay on it.
			keep_others: !fromUser,
			planned_start: toISODateTime(start),
			planned_end: toISODateTime(end),
		})
		emitChange('task', task.name)
		showToast({
			title: moveTitle(task, row, fromUser),
			text: `${task.subject} · ${clockLabel(startMin)}–${clockLabel(endMin)}`,
			icon: 'check',
		})
	} catch (error) {
		showToast({ title: "Couldn't move the task", text: error.message, icon: 'x', iconClasses: 'text-ink-red-4' })
		schedule.reload()
	}
}

function moveTitle(task, row, fromUser) {
	const people = (task.assignees || []).map((person) => person.user)
	if (fromUser && fromUser !== row.user) return `Reassigned to ${row.full_name}`
	// A backlog drop keeps whoever was already on the task, so say so.
	if (people.length && !people.includes(row.user)) return `Added ${row.full_name}`
	return `Scheduled for ${row.full_name}`
}

async function resizeBlock(task, startMin, endMin) {
	try {
		await callForTask(task.name, 'ob_projects.api.scheduling.reschedule_task', {
			task_name: task.name,
			planned_start: toISODateTime(atMinutes(date.value, startMin)),
			planned_end: toISODateTime(atMinutes(date.value, endMin)),
		})
		emitChange('task', task.name)
	} catch (error) {
		showToast({ title: "Couldn't resize the task", text: error.message, icon: 'x', iconClasses: 'text-ink-red-4' })
		schedule.reload()
	}
}

async function unschedule(task) {
	try {
		await callForTask(task.name, 'ob_projects.api.scheduling.unschedule_task', { task_name: task.name })
		emitChange('task', task.name)
		showToast({ title: 'Back in the backlog', text: task.subject, icon: 'check' })
	} catch (error) {
		showToast({ title: "Couldn't unschedule the task", text: error.message, icon: 'x', iconClasses: 'text-ink-red-4' })
		schedule.reload()
	}
}
</script>
