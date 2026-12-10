<template>
	<div class="flex h-full min-h-0 flex-col">
		<PageHeader title="My Day" :subtitle="subtitle">
			<template #controls>
				<TeamScopeChip />
				<div class="flex items-center gap-1">
					<Button variant="ghost" icon="lucide-chevron-left" label="Previous day" @click="shift(-1)" />
					<Button :label="isToday ? 'Today' : 'Back to today'" :disabled="isToday" @click="goTo(null)" />
					<Button variant="ghost" icon="lucide-chevron-right" label="Next day" @click="shift(1)" />
				</div>
			</template>
			<template #actions>
				<Chip
					v-if="submitted"
					tone="green"
					icon="lucide-check-check"
					:label="`${submitted.name} · ${formatDuration(totalHours * 60)}`"
					title="Submitted. Corrections are made in Desk."
				/>
				<template v-else>
					<Button icon-left="lucide-timer" label="Log time" @click="openEntry(null)" />
					<Button
						v-if="day.loaded"
						icon-left="lucide-check-check"
						:label="`Submit day · ${formatDuration(totalHours * 60)}`"
						:disabled="!timesheetRows.length"
						@click="submitOpen = true"
					/>
				</template>
				<Button variant="solid" icon-left="lucide-plus" label="New task" @click="openCreateTask({ assignee: session.user })" />
			</template>
		</PageHeader>

		<AsyncState :status="schedule.status" :error="schedule.error" @retry="schedule.reload">
			<div class="grid min-h-0 flex-1 grid-rows-[auto_minmax(0,1fr)] lg:grid-cols-[19rem_minmax(0,1fr)] 2xl:grid-cols-[24rem_minmax(0,1fr)] lg:grid-rows-1">
				<aside
					:class="[
						'max-h-72 overflow-y-auto border-b p-4 transition-colors lg:max-h-none lg:border-b-0 lg:border-r',
						removing ? 'border-outline-green-3 bg-surface-green-1' : 'border-outline-gray-2',
					]"
					aria-labelledby="unscheduled-heading"
					@dragover="onAsideDragOver"
					@dragleave="onAsideDragLeave"
					@drop.prevent="onAsideDrop"
				>
					<ReviewsWaiting v-if="reviews" :count="reviews" class="mb-5">
						<Dropdown v-if="!locked" :options="timeOptions({ title: 'Reviews' }, scheduleReviews)">
							<Button variant="ghost" icon-left="lucide-calendar-plus" label="Book time" />
						</Dropdown>
					</ReviewsWaiting>

					<section v-if="carriedOver.length" class="mb-5">
						<h2 class="flex items-baseline gap-2 text-base-semibold text-ink-gray-8">
							Carried over
							<span class="text-sm tabular-nums text-ink-gray-5">{{ carriedOver.length }}</span>
						</h2>
						<p class="mb-3 text-sm text-ink-gray-5">Started on an earlier day and not finished. Give it a time today.</p>
						<ul class="flex flex-col gap-2">
							<li v-for="task in carriedOver" :key="task.name" :draggable="!locked" class="rounded-5 border border-outline-amber-3 bg-surface-amber-1 p-2.5" :class="locked ? '' : 'cursor-grab active:cursor-grabbing'" @dragstart="startDrag($event, { task })">
								<button type="button" class="w-full text-left focus-visible:outline-none" @click="openTask(task.name)">
									<StatusDot :status="task.cycle_status" />
									<span class="mt-1 block text-base-medium leading-snug text-ink-gray-9">{{ task.subject }}</span>
								</button>
								<div class="mt-2 flex items-center gap-1.5">
									<Chip icon="lucide-timer" :label="formatDuration(sizeDuration(task))" />
									<Button v-if="!locked" class="ml-auto" variant="ghost" icon-left="lucide-calendar-plus" label="Today" @click="pickUp(task)" />
								</div>
							</li>
						</ul>
					</section>

					<h2 id="unscheduled-heading" class="flex items-baseline gap-2 text-base-semibold text-ink-gray-8">
						Not scheduled
						<span class="text-sm tabular-nums text-ink-gray-5">{{ unscheduled.length }}</span>
					</h2>
					<p class="mb-3 text-sm text-ink-gray-5">{{ hint }}</p>
					<ul v-if="unscheduled.length" class="flex flex-col gap-2">
						<li
							v-for="task in unscheduled"
							:key="task.name"
							:draggable="!locked"
							class="rounded-5 border border-outline-gray-2 bg-surface-base p-2.5"
							:class="locked ? '' : 'cursor-grab active:cursor-grabbing'"
							@dragstart="startDrag($event, { task })"
						>
							<button type="button" class="w-full text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3" @click="openTask(task.name)">
								<StatusDot :status="task.cycle_status" />
								<span class="mt-1 block text-base-medium leading-snug text-ink-gray-9">{{ task.subject }}</span>
							</button>
							<div class="mt-2 flex items-center gap-1.5">
								<Chip icon="lucide-timer" :label="formatDuration(sizeDuration(task))" :title="task.task_size ? `Size ${task.task_size}` : 'No size — books an hour'" />
								<Chip v-if="dueInfo(task.exp_end_date)" :tone="dueInfo(task.exp_end_date).tone" icon="lucide-calendar" :label="dueInfo(task.exp_end_date).label" />
								<Dropdown v-if="!locked" :options="timeOptions(task)" class="ml-auto">
									<Button variant="ghost" icon-left="lucide-calendar-plus" label="Schedule" />
								</Dropdown>
							</div>
						</li>
					</ul>
					<p v-else class="rounded-5 border border-dashed border-outline-gray-2 px-3 py-4 text-center text-sm text-ink-gray-4">
						Everything on your list has a time.
					</p>

					<!-- Work other apps on this site hand in through the ob_projects_day_sources hook. -->
					<section v-for="group in outsideGroups" :key="group.key" class="mt-5" :aria-label="group.label">
						<h2 class="flex items-baseline gap-2 text-base-semibold text-ink-gray-8">
							{{ group.label }}
							<span class="text-sm tabular-nums text-ink-gray-5">{{ group.cards.length }}</span>
						</h2>
						<ul class="mt-2 flex flex-col gap-2">
							<li
								v-for="card in group.cards"
								:key="`${card.doctype}:${card.name}`"
								:draggable="!locked"
								class="rounded-5 border border-outline-gray-2 bg-surface-base p-2.5"
								:class="locked ? '' : 'cursor-grab active:cursor-grabbing'"
								@dragstart="startDrag($event, { card })"
							>
								<a :href="card.url" class="block focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3">
									<span class="block text-base-medium leading-snug text-ink-gray-9">{{ card.title }}</span>
									<span v-if="card.subtitle" class="block truncate text-sm text-ink-gray-5">{{ card.subtitle }}</span>
								</a>
								<div class="mt-2 flex items-center gap-1.5">
									<Chip icon="lucide-timer" :label="formatDuration(cardMinutes(card))" />
									<Chip v-if="dueInfo(card.due)" :tone="dueInfo(card.due).tone" icon="lucide-calendar" :label="dueInfo(card.due).label" />
									<Dropdown v-if="!locked" :options="timeOptions(card, scheduleCard)" class="ml-auto">
										<Button variant="ghost" icon-left="lucide-calendar-plus" label="Schedule" />
									</Dropdown>
								</div>
							</li>
						</ul>
					</section>
				</aside>

				<div ref="timelineRef" class="min-h-0 overflow-y-auto">
					<div v-if="submitted" class="sticky top-0 z-20 flex flex-wrap items-center gap-2 border-b border-outline-green-3 bg-surface-green-1 px-4 py-2 text-sm text-ink-green-5">
						<Icon icon="lucide-check-check" class="size-4" />
						This day is on timesheet {{ submitted.name }} ({{ formatDuration(totalHours * 60) }}){{ submitted.ob_auto_submitted ? ', submitted automatically because it had not gone in by the set time' : '' }}. Corrections are made in Desk.
						<a v-if="session.is_system_manager" :href="deskUrl('Timesheet', submitted.name)" target="_blank" rel="noopener" class="font-medium underline">Open in Desk</a>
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
							:key="block.record.name"
							role="listitem"
							tabindex="0"
							:draggable="!locked && resize.preview?.id !== block.record.name"
							:class="['group absolute cursor-pointer overflow-hidden rounded-5 border-l-4 px-2 py-1 shadow-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-4', blockClass(block.record)]"
							:style="block.style"
							@dragstart="startDrag($event, { block: block.record })"
							@click="open(block.record)"
							@keydown.enter="open(block.record)"
						>
							<p v-if="block.compact" class="truncate text-sm">
								<span class="font-medium text-ink-gray-9">{{ block.title }}</span>
								<span class="text-ink-gray-6"> · {{ formatTime(block.start) }}–{{ formatTime(block.end) }}</span>
							</p>
							<template v-else>
								<p class="truncate text-base-medium text-ink-gray-9">{{ block.title }}</p>
								<p class="truncate text-sm text-ink-gray-6">
									{{ formatTime(block.start) }}–{{ formatTime(block.end) }} · {{ block.subtitle }}
								</p>
							</template>
							<a
								v-if="block.record.meet_link"
								:href="block.record.meet_link"
								target="_blank"
								rel="noopener"
								class="absolute bottom-2 right-1 inline-flex items-center gap-1 rounded-4 bg-surface-base px-1.5 py-0.5 text-xs-medium text-ink-gray-9 shadow-sm hover:bg-surface-gray-2"
								:aria-label="`Join the Meet call for ${block.title}`"
								@click.stop
							>
								<Icon icon="lucide-video" class="size-3.5" />
								Join
							</a>
							<button
								v-else-if="!locked"
								type="button"
								:class="['absolute top-1 rounded-4 bg-surface-base/80 p-1 text-ink-gray-6 opacity-0 transition-opacity hover:text-ink-gray-9 focus-visible:opacity-100 group-hover:opacity-100', canSplit(block) ? 'right-8' : 'right-1']"
								title="Make it a Google Meet call"
								aria-label="Make it a Google Meet call"
								@click.stop="openMeet(block.record)"
							>
								<Icon icon="lucide-video" class="size-3.5" />
							</button>
							<button
								v-if="!locked && canSplit(block)"
								type="button"
								class="absolute right-1 top-1 rounded-4 bg-surface-base/80 p-1 text-ink-gray-6 opacity-0 transition-opacity hover:text-ink-gray-9 focus-visible:opacity-100 group-hover:opacity-100"
								title="Stopped part way — split this sitting"
								aria-label="Split this sitting"
								@click.stop="splitAt(block)"
							>
								<Icon icon="lucide-scissors" class="size-3.5" />
							</button>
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

		<MeetDialog v-model:open="meetOpen" :block="meetBlock" @saved="onMeetSaved" />
		<TimeEntryDialog
			v-model:open="entryOpen"
			:block="editingBlock"
			:date="date"
			:activity-types="day.data?.activity_types || []"
			:default-activity-type="day.data?.default_activity_type"
			:suggested-start="nextFreeStart"
			@saved="reload"
		/>
		<SubmitDayDialog v-model:open="submitOpen" :date="date" :rows="timesheetRows" :total-hours="totalHours" @submitted="onSubmitted" />
	</div>
</template>

<script setup>
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import { showToast } from '@/utils/toast'
import { useRoute, useRouter } from 'vue-router'
import { Button, Dropdown, Icon } from 'frappe-ui'
import SubmitDayDialog from '@/components/day/SubmitDayDialog.vue'
import MeetDialog from '@/components/day/MeetDialog.vue'
import TimeEntryDialog from '@/components/day/TimeEntryDialog.vue'
import AsyncState from '@/components/ui/AsyncState.vue'
import Chip from '@/components/ui/Chip.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import StatusDot from '@/components/ui/StatusDot.vue'
import { call } from '@/api'
import { emitChange, onChange } from '@/realtime'
import { openCreateTask } from '@/composables/useCreate'
import { useBlockResize } from '@/composables/useBlockResize'
import { useQuery } from '@/composables/useQuery'
import ReviewsWaiting from '@/components/task/ReviewsWaiting.vue'
import { useTaskDrawer } from '@/composables/useTaskDrawer'
import { addDays, dueInfo, formatTime, parseDate, toISODateTime, todayISO } from '@/design/dates'
import { deskUrl } from '@/design/desk'
import { atMinutes, blockDuration, formatDuration, minutesOfDay, sizeDuration } from '@/design/schedule'
import { isDone } from '@/design/status'
import { useMeta } from '@/stores/meta'
import TeamScopeChip from '@/components/shell/TeamScopeChip.vue'
import { useTeams } from '@/stores/teams'
import { session } from '@/stores/session'

const START_HOUR = 7
const END_HOUR = 21
const HOUR_PX = 64
const HOURS = Array.from({ length: END_HOUR - START_HOUR + 1 }, (_, index) => START_HOUR + index)

const route = useRoute()
const router = useRouter()
const { openTask } = useTaskDrawer()
useMeta()
const teams = useTeams()

// "Today" is re-read every minute and on focus, so a tab left open overnight moves on.
const today = ref(todayISO())
const now = ref(new Date())
const date = computed(() => route.query.date || today.value)
const isToday = computed(() => date.value === today.value)

const schedule = useQuery('ob_projects.api.boards.get_schedule', () => ({ date: date.value, team: teams.current }))
// The same day as a timesheet: its rows, and whether it has gone in.
const day = useQuery('ob_projects.api.timesheets.get_day', () => ({ date: date.value }))
onChange('task', reload)
onChange('block', reload)

const dayBlocks = computed(() => schedule.data?.blocks || [])
const unscheduled = computed(() => schedule.data?.unscheduled || [])
const carriedOver = computed(() => schedule.data?.carried_over || [])
const reviews = computed(() => schedule.data?.reviews || 0)
// Grouped as the app that sent them labels them, in the order they arrived.
const outsideGroups = computed(() => {
	const groups = new Map()
	for (const card of schedule.data?.outside || []) {
		const key = card.group || 'other'
		if (!groups.has(key)) groups.set(key, { key, label: card.group_label || 'From other apps', cards: [] })
		groups.get(key).cards.push(card)
	}
	return [...groups.values()]
})
const timesheetRows = computed(() => day.data?.rows || [])
const totalHours = computed(() => day.data?.total_hours || 0)
const submitted = computed(() => day.data?.timesheet || null)
// A submitted day is a record of what happened, so it stops being editable here.
const locked = computed(() => Boolean(submitted.value))

const hint = computed(() => {
	if (locked.value) return 'This day is submitted. Corrections are made in Desk.'
	if (removing.value) return 'Drop here to take it off the timeline.'
	return 'Drag a task onto the timeline, or drag a block back here to take it off.'
})

const resize = useBlockResize({
	axis: 'y',
	minutesPerPixel: () => 60 / HOUR_PX,
	save: ({ item, startMin, endMin }) => moveBlock(item, startMin, endMin),
})

const subtitle = computed(() => {
	const label = parseDate(date.value).toLocaleDateString(undefined, { weekday: 'long', day: 'numeric', month: 'long' })
	if (!schedule.loaded) return label
	const logged = totalHours.value ? ` · ${formatDuration(totalHours.value * 60)} logged` : ''
	return `${label} · ${dayBlocks.value.length} ${dayBlocks.value.length === 1 ? 'block' : 'blocks'}${logged}`
})

const nextFreeStart = computed(() => {
	const ends = dayBlocks.value.map((record) => minutesOfDay(parseDate(record.to_time)))
	return ends.length ? Math.min(Math.max(...ends), 21 * 60 + 45) : 9 * 60
})

const blocks = computed(() => {
	const timed = dayBlocks.value
		.map((record) => {
			const start = parseDate(record.from_time)
			let end = parseDate(record.to_time)
			// While its edge is being dragged the block follows the pointer, not what is saved.
			if (resize.preview?.id === record.name) {
				end = new Date(start)
				end.setHours(0, resize.preview.endMin, 0, 0)
			}
			return {
				record,
				start,
				end,
				minutes: Math.round((end - start) / 60000),
				title: record.subject || record.title,
				subtitle: record.project_name || record.reference_name || record.activity_type || 'Your own time',
			}
		})
		.sort((a, b) => a.start - b.start)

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
		const height = Math.max(26, (block.minutes * HOUR_PX) / 60 - 2)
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
const removing = ref(false)
const entryOpen = ref(false)
const editingBlock = ref(null)
const submitOpen = ref(false)

function minutesFromStart(value) {
	return (value.getHours() - START_HOUR) * 60 + value.getMinutes()
}

function hourLabel(hour) {
	return new Date(2000, 0, 1, hour).toLocaleTimeString(undefined, { hour: 'numeric' })
}

function blockClass(record) {
	if (!record.task) return 'border-violet-500 bg-surface-violet-1'
	if (isDone(record.cycle_status)) return 'border-green-500 bg-surface-green-1'
	if (record.bounce_count) return 'border-red-500 bg-surface-red-1'
	return 'border-blue-500 bg-surface-blue-1'
}

function reload() {
	schedule.reload()
	day.reload()
}

function open(record) {
	if (record.task) return openTask(record.task)
	// Booked against another app's record: its page is where the work is.
	if (record.reference_url) return (window.location.href = record.reference_url)
	openEntry(record)
}

const meetOpen = ref(false)
const meetBlock = ref(null)

function openMeet(record) {
	meetBlock.value = record
	meetOpen.value = true
}

function onMeetSaved(row) {
	// The dialog stays open on the new link, so it can be copied straight away.
	meetBlock.value = row
	reload()
}

function openEntry(record) {
	if (locked.value) return
	editingBlock.value = record
	entryOpen.value = true
}

function onSubmitted(data) {
	day.setData(data)
	schedule.reload()
}

function startDrag(event, payload) {
	if (locked.value || payload.block?.locked) return event.preventDefault()
	dragging.value = payload
	event.dataTransfer.setData('text/plain', payload.block?.name || payload.task?.name || payload.card.name)
	event.dataTransfer.effectAllowed = 'move'
}

function onAsideDragOver(event) {
	if (locked.value || !dragging.value?.block) return
	event.preventDefault()
	event.dataTransfer.dropEffect = 'move'
	removing.value = true
}

function onAsideDragLeave(event) {
	if (!event.currentTarget.contains(event.relatedTarget)) removing.value = false
}

function onAsideDrop() {
	const payload = dragging.value
	removing.value = false
	dragging.value = null
	if (payload?.block) removeBlock(payload.block)
}

function onDrop(event, hour) {
	dropHour.value = null
	const payload = dragging.value
	dragging.value = null
	if (locked.value || !payload) return
	const rect = event.currentTarget.getBoundingClientRect()
	// Quarter hours, as the Log time dialog offers: blocks can follow each other in 15-minute steps.
	const quarter = Math.min(3, Math.max(0, Math.floor(((event.clientY - rect.top) / HOUR_PX) * 4)))
	const startMin = hour * 60 + quarter * 15
	if (payload.block) return moveBlock(payload.block, startMin, startMin + blockDuration(payload.block))
	if (payload.card) return scheduleCard(payload.card, startMin)
	scheduleTask(payload.task, startMin)
}

function timeOptions(item, schedule = scheduleTask) {
	return [9, 10, 11, 12, 14, 15, 16, 17].map((hour) => ({
		label: hourLabel(hour),
		onClick: () => schedule(item, hour * 60),
	}))
}

function cardMinutes(card) {
	return card.minutes || 30
}

async function scheduleCard(card, startMin) {
	const minutes = cardMinutes(card)
	try {
		await call('ob_projects.api.blocks.create_block', {
			title: card.title,
			reference_doctype: card.doctype,
			reference_name: card.name,
			reference_url: card.url,
			from_time: toISODateTime(atMinutes(date.value, startMin)),
			to_time: toISODateTime(atMinutes(date.value, startMin + minutes)),
		})
		emitChange('block')
		showToast({ title: `Scheduled ${clockRange(startMin, minutes)}`, text: card.title, icon: 'lucide-check' })
	} catch (error) {
		showToast({ title: "Couldn't schedule it", text: error.message, icon: 'lucide-x', iconClasses: 'text-ink-red-7' })
	}
}

// One sitting for the queue as a whole: booking a block per review task would
// fill the day with them again.
async function scheduleReviews(item, startMin) {
	const minutes = 60
	try {
		await call('ob_projects.api.blocks.create_block', {
			title: item.title,
			from_time: toISODateTime(atMinutes(date.value, startMin)),
			to_time: toISODateTime(atMinutes(date.value, startMin + minutes)),
		})
		emitChange('block')
		showToast({ title: `Scheduled ${clockRange(startMin, minutes)}`, text: item.title, icon: 'lucide-check' })
	} catch (error) {
		showToast({ title: "Couldn't book review time", text: error.message, icon: 'lucide-x', iconClasses: 'text-ink-red-7' })
	}
}

function pickUp(task) {
	// Carried over: put it back on the day at the next half hour.
	const startMin = isToday.value ? Math.ceil(minutesOfDay(now.value) / 30) * 30 : 9 * 60
	scheduleTask(task, startMin)
}

async function scheduleTask(task, startMin) {
	const minutes = sizeDuration(task)
	try {
		await call('ob_projects.api.blocks.create_block', {
			task: task.name,
			from_time: toISODateTime(atMinutes(date.value, startMin)),
			to_time: toISODateTime(atMinutes(date.value, startMin + minutes)),
		})
		emitChange('task', task.name)
		showToast({ title: `Scheduled ${clockRange(startMin, minutes)}`, text: task.subject, icon: 'lucide-check' })
	} catch (error) {
		showToast({ title: "Couldn't schedule the task", text: error.message, icon: 'lucide-x', iconClasses: 'text-ink-red-7' })
	}
}

async function moveBlock(record, startMin, endMin) {
	try {
		await call('ob_projects.api.blocks.move_block', {
			name: record.name,
			from_time: toISODateTime(atMinutes(date.value, startMin)),
			to_time: toISODateTime(atMinutes(date.value, endMin)),
		})
		emitChange('task', record.task)
		reload()
	} catch (error) {
		showToast({ title: "Couldn't move the block", text: error.message, icon: 'lucide-x', iconClasses: 'text-ink-red-7' })
		reload()
	}
}

async function removeBlock(record) {
	try {
		await call('ob_projects.api.blocks.delete_block', { name: record.name })
		emitChange('task', record.task)
		showToast({ title: 'Off the timeline', text: record.subject || record.title, icon: 'lucide-check' })
		reload()
	} catch (error) {
		showToast({ title: "Couldn't take it off", text: error.message, icon: 'lucide-x', iconClasses: 'text-ink-red-7' })
		reload()
	}
}

// Any sitting long enough to leave a quarter hour either side, with a task or not.
const canSplit = (block) => block.minutes >= 30

async function splitAt(block) {
	// Split in the middle, to the nearest quarter hour: drag the second sitting
	// to when the work actually picked up again.
	const half = Math.min(Math.max(Math.round(block.minutes / 2 / 15) * 15, 15), block.minutes - 15)
	const at = new Date(block.start.getTime() + half * 60000)
	try {
		await call('ob_projects.api.blocks.split_block', { name: block.record.name, at_time: toISODateTime(at) })
		if (block.record.task) emitChange('task', block.record.task)
		showToast({ title: `Split at ${formatTime(at)}`, text: 'Drag the second sitting to when you picked it up again.', icon: 'lucide-scissors' })
		reload()
	} catch (error) {
		showToast({ title: "Couldn't split the block", text: error.message, icon: 'lucide-x', iconClasses: 'text-ink-red-7' })
	}
}

function clockRange(startMin, minutes) {
	const start = atMinutes(date.value, startMin)
	return `${formatTime(start)}–${formatTime(new Date(start.getTime() + minutes * 60000))}`
}

function startResize(event, block) {
	resize.start(event, {
		id: block.record.name,
		startMin: minutesOfDay(block.start),
		endMin: minutesOfDay(block.end),
		item: block.record,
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
