<template>
	<div class="flex h-full min-h-0 flex-col">
		<PageHeader title="My Day" :subtitle="subtitle">
			<template #controls>
				<div class="flex items-center gap-1">
					<Button variant="ghost" icon="chevron-left" label="Previous day" @click="shift(-1)" />
					<Button :label="isToday ? 'Today' : 'Back to today'" :disabled="isToday" @click="goTo(null)" />
					<Button variant="ghost" icon="chevron-right" label="Next day" @click="shift(1)" />
				</div>
			</template>
			<template #actions>
				<Chip
					v-if="submitted"
					tone="green"
					icon="check-check"
					:label="`${submitted.name} · ${formatDuration(submitted.total_hours * 60)}`"
					:title="`Submitted. Corrections are made in Desk.`"
				/>
				<template v-else>
					<Button icon-left="timer" label="Log time" @click="openEntry(null)" />
					<Button
						v-if="day.loaded"
						icon-left="lucide-check-check"
						:label="`Submit day · ${formatDuration(totalHours * 60)}`"
						:disabled="!timesheetRows.length"
						@click="submitOpen = true"
					/>
				</template>
				<Button variant="solid" icon-left="plus" label="New task" @click="openCreateTask({ assignee: session.user })" />
			</template>
		</PageHeader>

		<AsyncState :status="schedule.status" :error="schedule.error" @retry="schedule.reload">
			<div class="grid min-h-0 flex-1 grid-rows-[auto_minmax(0,1fr)] lg:grid-cols-[19rem_minmax(0,1fr)] 2xl:grid-cols-[24rem_minmax(0,1fr)] lg:grid-rows-1">
				<aside
					:class="[
						'max-h-72 overflow-y-auto border-b p-4 transition-colors lg:max-h-none lg:border-b-0 lg:border-r',
						unscheduling ? 'border-outline-green-2 bg-surface-green-1' : 'border-outline-gray-2',
					]"
					aria-labelledby="unscheduled-heading"
					@dragover="onBacklogDragOver"
					@dragleave="onBacklogDragLeave"
					@drop.prevent="onBacklogDrop"
				>
					<h2 id="unscheduled-heading" class="flex items-baseline gap-2 text-base font-semibold text-ink-gray-8">
						Not scheduled
						<span class="text-sm font-normal tabular-nums text-ink-gray-5">{{ unscheduled.length }}</span>
					</h2>
					<p class="mb-3 text-sm text-ink-gray-5">
						{{ hint }}
					</p>
					<ul v-if="unscheduled.length" class="flex flex-col gap-2">
						<li
							v-for="task in unscheduled"
							:key="task.name"
							:draggable="!locked"
							class="rounded-md border border-outline-gray-2 bg-surface-white p-2.5"
							:class="locked ? '' : 'cursor-grab active:cursor-grabbing'"
							@dragstart="startDrag($event, { kind: 'task', task })"
						>
							<button type="button" class="w-full text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3" @click="openTask(task.name)">
								<StatusDot :status="task.cycle_status" />
								<span class="mt-1 block text-base font-medium leading-snug text-ink-gray-9">{{ task.subject }}</span>
							</button>
							<div class="mt-2 flex items-center gap-1.5">
								<Chip icon="timer" :label="formatDuration(sizeDuration(task))" :title="task.task_size ? `Size ${task.task_size}` : 'No size — books an hour'" />
								<Chip v-if="dueInfo(task.exp_end_date)" :tone="dueInfo(task.exp_end_date).tone" icon="calendar" :label="dueInfo(task.exp_end_date).label" />
								<Dropdown v-if="!locked" :options="timeOptions(task)" class="ml-auto">
									<Button variant="ghost" icon-left="lucide-calendar-plus" label="Schedule" />
								</Dropdown>
							</div>
						</li>
					</ul>
					<p v-else class="rounded-md border border-dashed border-outline-gray-2 px-3 py-4 text-center text-sm text-ink-gray-4">
						Everything on your list has a time.
					</p>
				</aside>

				<div ref="timelineRef" class="min-h-0 overflow-y-auto">
					<div v-if="submitted" class="sticky top-0 z-20 flex flex-wrap items-center gap-2 border-b border-outline-green-2 bg-surface-green-1 px-4 py-2 text-sm text-ink-green-3">
						<Icon icon="lucide-check-check" class="size-4" />
						This day is on timesheet {{ submitted.name }} ({{ formatDuration(submitted.total_hours * 60) }}). Corrections are made in Desk.
					</div>
					<div v-else-if="anyTime.length" class="sticky top-0 z-20 flex flex-wrap items-center gap-2 border-b border-outline-gray-2 bg-surface-white px-4 py-2">
						<span class="text-sm text-ink-gray-5">Any time</span>
						<button
							v-for="task in anyTime"
							:key="task.name"
							type="button"
							draggable="true"
							class="rounded bg-surface-gray-2 px-2 py-0.5 text-sm text-ink-gray-8 hover:bg-surface-gray-3"
							@dragstart="startDrag($event, { kind: 'task', task })"
							@click="openTask(task.name)"
						>
							{{ task.subject }}
						</button>
					</div>

					<div class="relative" :style="{ height: `${HOURS.length * HOUR_PX}px` }" role="list" aria-label="Timeline">
						<div
							v-for="hour in HOURS"
							:key="hour"
							:class="['absolute inset-x-0 flex border-t border-outline-gray-1', dropHour === hour && 'bg-surface-gray-2']"
							:style="{ top: `${(hour - START_HOUR) * HOUR_PX}px`, height: `${HOUR_PX}px` }"
							@dragover.prevent="dropHour = hour"
							@dragleave="dropHour = null"
							@drop.prevent="onDrop($event, hour)"
						>
							<span class="w-16 shrink-0 pr-3 pt-1 text-right text-sm tabular-nums text-ink-gray-4">{{ hourLabel(hour) }}</span>
						</div>

						<div v-if="nowTop !== null" class="pointer-events-none absolute left-16 right-0 z-10 flex items-center" :style="{ top: `${nowTop}px` }" aria-hidden="true">
							<span class="-ml-1 size-2 rounded-full bg-red-500" />
							<span class="h-0.5 flex-1 bg-red-500" />
						</div>

						<article
							v-for="block in blocks"
							:key="block.key"
							role="listitem"
							tabindex="0"
							:draggable="!locked && !resize.preview"
							:class="['absolute cursor-pointer overflow-hidden rounded-md border-l-4 px-2 py-1 shadow-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-4', blockClass(block)]"
							:style="block.style"
							@dragstart="startDrag($event, block)"
							@click="open(block)"
							@keydown.enter="open(block)"
						>
							<p v-if="block.compact" class="truncate text-sm">
								<span class="font-medium text-ink-gray-9">{{ block.title }}</span>
								<span class="text-ink-gray-6"> · {{ formatTime(block.start) }}–{{ formatTime(block.end) }}</span>
							</p>
							<template v-else>
								<p class="truncate text-base font-medium text-ink-gray-9">{{ block.title }}</p>
								<p class="truncate text-sm text-ink-gray-6">
									{{ formatTime(block.start) }}–{{ formatTime(block.end) }} · {{ block.subtitle }}
								</p>
							</template>
							<span
								v-if="!locked"
								class="absolute inset-x-0 bottom-0 h-2 cursor-ns-resize"
								title="Drag to change how long this took"
								@pointerdown.stop.prevent="startResize($event, block)"
								@click.stop
							/>
						</article>
					</div>
				</div>
			</div>
		</AsyncState>

		<TimeEntryDialog
			v-model:open="entryOpen"
			:entry="editingEntry"
			:date="date"
			:activity-types="activityTypes"
			:default-activity-type="day.data?.default_activity_type"
			@saved="onDayChanged"
		/>
		<SubmitDayDialog v-model:open="submitOpen" :date="date" :rows="timesheetRows" :total-hours="totalHours" @submitted="onDayChanged" />
	</div>
</template>

<script setup>
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import { showToast } from '@/utils/toast'
import { useRoute, useRouter } from 'vue-router'
import { Button, Dropdown } from 'frappe-ui'
import Icon from '@/components/Icon.vue'
import SubmitDayDialog from '@/components/day/SubmitDayDialog.vue'
import TimeEntryDialog from '@/components/day/TimeEntryDialog.vue'
import AsyncState from '@/components/ui/AsyncState.vue'
import Chip from '@/components/ui/Chip.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import StatusDot from '@/components/ui/StatusDot.vue'
import { call, callForTask } from '@/api'
import { emitChange, onChange } from '@/realtime'
import { openCreateTask } from '@/composables/useCreate'
import { useBlockResize } from '@/composables/useBlockResize'
import { useQuery } from '@/composables/useQuery'
import { useTaskDrawer } from '@/composables/useTaskDrawer'
import { addDays, dueInfo, formatTime, parseDate, toISODateTime, todayISO } from '@/design/dates'
import { atMinutes, formatDuration, minutesOfDay, plannedDuration, sizeDuration } from '@/design/schedule'
import { isDone } from '@/design/status'
import { useMeta } from '@/stores/meta'
import { session } from '@/stores/session'

const START_HOUR = 7
const END_HOUR = 21
const HOUR_PX = 64
const HOURS = Array.from({ length: END_HOUR - START_HOUR + 1 }, (_, index) => START_HOUR + index)

const route = useRoute()
const router = useRouter()
const { openTask } = useTaskDrawer()
useMeta()

// "Today" is re-read every minute and on focus, so a tab left open overnight moves on.
const today = ref(todayISO())
const now = ref(new Date())
const date = computed(() => route.query.date || today.value)
const isToday = computed(() => date.value === today.value)

const schedule = useQuery('ob_projects.api.boards.get_schedule', () => ({ start: date.value, end: date.value }))
// The day as a timesheet: its rows, the time logged against no task, and whether it went in.
const day = useQuery('ob_projects.api.timesheets.get_day', () => ({ date: date.value }))
onChange('task', () => {
	schedule.reload()
	day.reload()
})

const scheduled = computed(() => schedule.data?.scheduled || [])
const unscheduled = computed(() => schedule.data?.unscheduled || [])
const anyTime = computed(() => scheduled.value.filter((task) => !task.planned_start))
const entries = computed(() => day.data?.entries || [])
const timesheetRows = computed(() => day.data?.rows || [])
const totalHours = computed(() => day.data?.total_hours || 0)
const submitted = computed(() => day.data?.timesheet || null)
// A submitted day is a record of what happened, so it stops being editable here.
const locked = computed(() => Boolean(submitted.value))
const activityTypes = computed(() => day.data?.activity_types || [])

const hint = computed(() => {
	if (locked.value) return 'This day is submitted. Corrections are made in Desk.'
	if (unscheduling.value) return 'Drop here to take it off the timeline.'
	return 'Drag a task onto the timeline, or drag one back here to unschedule it.'
})

const resize = useBlockResize({
	axis: 'y',
	minutesPerPixel: () => 60 / HOUR_PX,
	save: ({ item, startMin, endMin }) => saveSlot(item, startMin, endMin),
})

const subtitle = computed(() => {
	const label = parseDate(date.value).toLocaleDateString(undefined, { weekday: 'long', day: 'numeric', month: 'long' })
	if (!schedule.loaded) return label
	const logged = totalHours.value ? ` · ${formatDuration(totalHours.value * 60)} logged` : ''
	return `${label} · ${scheduled.value.length} planned${logged}`
})

/** Everything drawn on the timeline: scheduled tasks, plus time logged against none. */
const timedItems = computed(() => {
	const items = scheduled.value
		.filter((task) => task.planned_start)
		.map((task) => {
			const start = parseDate(task.planned_start)
			const planned = task.planned_end ? parseDate(task.planned_end) : null
			return {
				kind: 'task',
				key: `task:${task.name}`,
				task,
				title: task.subject,
				subtitle: task.project_name,
				start,
				end: planned && planned > start ? planned : new Date(start.getTime() + sizeDuration(task) * 60000),
			}
		})
	const logged = entries.value.map((entry) => ({
		kind: 'entry',
		key: `entry:${entry.name}`,
		entry,
		title: entry.title,
		subtitle: entry.activity_type || 'Your own time',
		start: parseDate(entry.from_time),
		end: parseDate(entry.to_time),
	}))
	return [...items, ...logged].sort((a, b) => a.start - b.start)
})

const blocks = computed(() => {
	const timed = timedItems.value.map((item) => {
		// While its edge is being dragged the block follows the pointer, not what is saved.
		if (resize.preview?.id !== item.key) return item
		const end = new Date(item.start)
		end.setHours(0, resize.preview.endMin, 0, 0)
		return { ...item, end }
	})

	// Overlapping work shares the row side by side.
	const lanesEnd = []
	for (const block of timed) {
		let lane = lanesEnd.findIndex((end) => end <= block.start)
		if (lane === -1) lane = lanesEnd.length
		lanesEnd[lane] = block.end
		block.lane = lane
	}
	const laneCount = Math.max(1, lanesEnd.length)

	return timed.map((block) => {
		const top = Math.max(0, minutesFromStart(block.start)) * (HOUR_PX / 60)
		const height = Math.max(26, ((block.end - block.start) / 60000) * (HOUR_PX / 60) - 2)
		return {
			...block,
			// A quarter-hour block has room for one line, not two.
			compact: height < 40,
			style: {
				top: `${top}px`,
				height: `${height}px`,
				left: `calc(4.5rem + (100% - 5.25rem) * ${block.lane / laneCount})`,
				width: `calc((100% - 5.25rem) / ${laneCount} - 4px)`,
			},
		}
	})
})

const nowTop = computed(() => {
	if (!isToday.value) return null
	const minutes = minutesFromStart(now.value)
	return minutes < 0 || minutes > (END_HOUR - START_HOUR + 1) * 60 ? null : minutes * (HOUR_PX / 60)
})

const dropHour = ref(null)
const timelineRef = ref(null)
const dragging = ref(null)
const unscheduling = ref(false)
const entryOpen = ref(false)
const editingEntry = ref(null)
const submitOpen = ref(false)

function minutesFromStart(value) {
	return (value.getHours() - START_HOUR) * 60 + value.getMinutes()
}

function hourLabel(hour) {
	return new Date(2000, 0, 1, hour).toLocaleTimeString(undefined, { hour: 'numeric' })
}

function blockClass(block) {
	if (block.kind === 'entry') return 'border-violet-500 bg-surface-violet-1'
	if (isDone(block.task.cycle_status)) return 'border-green-500 bg-surface-green-1'
	if (block.task.bounce_count) return 'border-red-500 bg-surface-red-1'
	return 'border-blue-500 bg-surface-blue-1'
}

function open(block) {
	if (block.kind === 'entry') return openEntry(block.entry)
	openTask(block.task.name)
}

function openEntry(entry) {
	if (locked.value) return
	editingEntry.value = entry
	entryOpen.value = true
}

function onDayChanged(data) {
	day.setData(data)
	schedule.reload()
}

function startDrag(event, block) {
	if (locked.value) return event.preventDefault()
	dragging.value = block
	event.dataTransfer.setData('text/plain', block.key || block.task.name)
	event.dataTransfer.effectAllowed = 'move'
}

function onBacklogDragOver(event) {
	if (locked.value || dragging.value?.kind !== 'task' || !dragging.value.task.planned_start) return
	event.preventDefault()
	event.dataTransfer.dropEffect = 'move'
	unscheduling.value = true
}

function onBacklogDragLeave(event) {
	if (!event.currentTarget.contains(event.relatedTarget)) unscheduling.value = false
}

function onBacklogDrop() {
	const block = dragging.value
	unscheduling.value = false
	dragging.value = null
	if (block?.kind === 'task' && block.task.planned_start) unschedule(block.task)
}

function onDrop(event, hour) {
	dropHour.value = null
	const block = dragging.value
	dragging.value = null
	if (locked.value) return
	const rect = event.currentTarget.getBoundingClientRect()
	const minute = event.clientY - rect.top >= HOUR_PX / 2 ? 30 : 0
	const startMin = hour * 60 + minute
	if (block) return moveBlock(block, startMin)

	// Dropped from the not-scheduled list, which carries the task's name.
	const task = unscheduled.value.find((row) => row.name === event.dataTransfer.getData('text/plain'))
	if (task) scheduleAt(task, startMin, plannedDuration(task))
}

function moveBlock(block, startMin) {
	const minutes = Math.round((block.end - block.start) / 60000)
	if (block.kind === 'entry') return saveEntryTimes(block.entry, startMin, startMin + minutes)
	scheduleAt(block.task, startMin, minutes)
}

function saveSlot(item, startMin, endMin) {
	if (item.kind === 'entry') return saveEntryTimes(item.entry, startMin, endMin)
	return scheduleAt(item.task, startMin, endMin - startMin)
}

function timeOptions(task) {
	return [9, 10, 11, 12, 14, 15, 16, 17].map((hour) => ({
		label: hourLabel(hour),
		onClick: () => scheduleAt(task, hour * 60, plannedDuration(task)),
	}))
}

async function scheduleAt(task, startMin, durationMin) {
	const start = atMinutes(date.value, startMin)
	const end = new Date(start.getTime() + durationMin * 60000)
	try {
		await callForTask(task.name, 'ob_projects.api.scheduling.reschedule_task', {
			task_name: task.name,
			planned_start: toISODateTime(start),
			planned_end: toISODateTime(end),
		})
		emitChange('task', task.name)
		showToast({
			title: `Scheduled ${formatTime(start)}–${formatTime(end)}`,
			text: `${task.subject} · ${formatDuration(durationMin)}`,
			icon: 'check',
		})
	} catch (error) {
		showToast({ title: "Couldn't schedule the task", text: error.message, icon: 'x', iconClasses: 'text-ink-red-4' })
	}
}

async function saveEntryTimes(entry, startMin, endMin) {
	try {
		onDayChanged(
			await call('ob_projects.api.timesheets.save_time_entry', {
				name: entry.name,
				title: entry.title,
				activity_type: entry.activity_type,
				from_time: toISODateTime(atMinutes(date.value, startMin)),
				to_time: toISODateTime(atMinutes(date.value, endMin)),
			}),
		)
	} catch (error) {
		showToast({ title: "Couldn't move the time", text: error.message, icon: 'x', iconClasses: 'text-ink-red-4' })
		day.reload()
	}
}

async function unschedule(task) {
	try {
		await callForTask(task.name, 'ob_projects.api.scheduling.unschedule_task', { task_name: task.name })
		emitChange('task', task.name)
		showToast({ title: 'Back on the not-scheduled list', text: task.subject, icon: 'check' })
	} catch (error) {
		showToast({ title: "Couldn't unschedule the task", text: error.message, icon: 'x', iconClasses: 'text-ink-red-4' })
		schedule.reload()
	}
}

function startResize(event, block) {
	resize.start(event, {
		id: block.key,
		startMin: minutesOfDay(block.start),
		endMin: minutesOfDay(block.end),
		item: block,
	})
}

function goTo(value) {
	router.replace({ query: { ...route.query, date: value || undefined } })
}

function shift(days) {
	const next = addDays(date.value, days)
	goTo(next === today.value ? null : next)
}

function tick() {
	today.value = todayISO()
	now.value = new Date()
}

let timer = null
onMounted(() => {
	timer = setInterval(tick, 60 * 1000)
	window.addEventListener('focus', tick)
})
onUnmounted(() => {
	clearInterval(timer)
	window.removeEventListener('focus', tick)
})

// Open the timeline scrolled to the working day (or to now).
watch(
	() => schedule.loaded,
	async (loaded) => {
		if (!loaded) return
		await nextTick()
		const anchor = nowTop.value ?? (9 - START_HOUR) * HOUR_PX
		timelineRef.value?.scrollTo({ top: Math.max(0, anchor - HOUR_PX) })
	},
)
</script>
