<template>
	<div ref="scrollerRef" class="min-h-0 min-w-0 flex-1 overflow-auto">
		<div class="relative" :style="{ width: `${HEADER_W + trackWidth}px`, minWidth: '100%' }">
			<div class="sticky top-0 z-20 flex border-b border-outline-gray-2 bg-surface-base">
				<div class="sticky left-0 z-10 flex shrink-0 items-center border-r border-outline-gray-2 bg-surface-base px-4 text-sm-medium text-ink-gray-5" :style="{ width: `${HEADER_W}px` }">
					{{ rows.length }} {{ rows.length === 1 ? 'person' : 'people' }}
				</div>
				<div class="relative h-9 shrink-0" :style="{ width: `${trackWidth}px` }">
					<span
						v-for="hour in hours"
						:key="hour"
						class="absolute inset-y-0 flex items-center border-l border-outline-gray-1 pl-1.5 text-sm tabular-nums text-ink-gray-5"
						:style="{ left: `${x(hour * 60)}px` }"
					>
						{{ clockLabel(hour * 60).replace(':00', '') }}
					</span>
					<span v-if="nowMin !== null" class="absolute bottom-0 h-2 w-0.5 bg-red-500" :style="{ left: `${x(nowMin)}px` }" aria-hidden="true" />
				</div>
			</div>

			<div v-for="row in rows" :key="row.user" class="flex border-b border-outline-gray-1">
				<ResourceRowHeader :row="row" :width="HEADER_W" />
				<div
					class="relative shrink-0"
					:style="{ width: `${trackWidth}px`, height: `${rowHeight(row)}px` }"
					@dragover.prevent="onDragOver($event, row)"
					@dragleave="onDragLeave($event, row)"
					@drop.prevent="onDrop(row)"
				>
					<div class="pointer-events-none absolute inset-y-0 left-0 bg-surface-gray-1" :style="{ width: `${x(workStartMin)}px` }" />
					<div class="pointer-events-none absolute inset-y-0 right-0 bg-surface-gray-1" :style="{ left: `${x(workEndMin)}px` }" />
					<div v-for="hour in hours" :key="hour" class="pointer-events-none absolute inset-y-0 border-l border-outline-gray-1" :style="{ left: `${x(hour * 60)}px` }" />

					<button
						v-for="slot in row.free"
						:key="slot.startMin"
						type="button"
						class="group absolute flex items-center justify-center gap-1 rounded-5 border border-dashed border-transparent text-sm text-ink-gray-4 transition-colors hover:border-outline-green-3 hover:bg-surface-green-1 hover:text-ink-green-5 focus-visible:border-outline-green-3 focus-visible:bg-surface-green-1 focus-visible:text-ink-green-5 focus-visible:outline-none"
						:style="{ left: `${x(slot.startMin) + 2}px`, width: `${x(slot.endMin) - x(slot.startMin) - 4}px`, top: `${ROW_PAD}px`, bottom: `${ROW_PAD}px` }"
						:aria-label="`${row.full_name} is free ${clockLabel(slot.startMin)} to ${clockLabel(slot.endMin)}. Assign work`"
						@click="$emit('slot', row, slot)"
					>
						<Icon icon="lucide-plus" class="size-3.5 opacity-0 group-hover:opacity-100 group-focus-visible:opacity-100" />
						<span v-if="x(slot.endMin) - x(slot.startMin) > 110" class="opacity-70 group-hover:opacity-100">Free {{ formatDuration(slot.endMin - slot.startMin) }}</span>
					</button>

					<div
						v-if="preview?.user === row.user"
						class="pointer-events-none absolute z-10 rounded-5 border-2 border-dashed border-outline-gray-4 bg-surface-gray-2"
						:style="{ left: `${x(preview.startMin)}px`, width: `${x(preview.endMin) - x(preview.startMin)}px`, top: `${ROW_PAD}px`, height: `${LANE_H - 6}px` }"
					>
						<span class="px-2 text-xs-medium text-ink-gray-7">
							{{ clockLabel(preview.startMin) }} · {{ formatDuration(preview.endMin - preview.startMin) }}
						</span>
					</div>

					<button
						v-for="block in row.blocks"
						:key="block.block.name"
						type="button"
						:draggable="resize.preview?.id !== block.block.name && !block.block.locked"
						:class="[
							'absolute flex flex-col overflow-hidden rounded-5 border-l-[3px] px-2 py-1 text-left shadow-sm transition-shadow hover:shadow-md focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-4',
							blockTone(block.block),
							block.conflict && 'ring-1 ring-red-500',
							block.block.locked ? 'cursor-not-allowed' : 'cursor-grab active:cursor-grabbing',
						]"
						:style="{
							left: `${x(block.startMin) + 1}px`,
							width: `${Math.max(24, x(endOf(block)) - x(block.startMin) - 2)}px`,
							top: `${ROW_PAD + block.lane * LANE_H}px`,
							height: `${LANE_H - 6}px`,
						}"
						:title="blockTitle(block)"
						:aria-label="blockTitle(block)"
						@dragstart="onBlockDragStart($event, block, row)"
						@dragend="endDrag"
						@click="$emit('open', block.block)"
					>
						<span class="flex min-w-0 items-center gap-1 text-sm-medium text-ink-gray-9">
							<Icon v-if="block.conflict" icon="lucide-triangle-alert" class="size-3 shrink-0 text-ink-red-7" />
							<Icon v-else-if="!block.block.task" icon="lucide-timer" class="size-3 shrink-0 text-ink-gray-5" />
							<span class="truncate">{{ block.block.subject || block.block.title }}</span>
						</span>
						<span class="flex min-w-0 items-center gap-1.5 text-xs text-ink-gray-6">
							<span class="truncate">{{ clockLabel(block.startMin) }} · {{ block.block.project_name || block.block.activity_type || 'Own time' }}</span>
							<Icon v-if="block.block.locked" icon="lucide-lock" class="ml-auto size-3 shrink-0" title="On a submitted timesheet" />
						</span>
						<span
							v-if="!block.block.locked && x(endOf(block)) - x(block.startMin) > 48"
							class="absolute inset-y-0 right-0 w-2 cursor-ew-resize"
							title="Drag to change how long this took"
							@pointerdown.stop.prevent="startResize($event, block)"
							@click.stop
						/>
					</button>

					<div v-if="nowMin !== null" class="pointer-events-none absolute inset-y-0 z-10 w-0.5 bg-red-500" :style="{ left: `${x(nowMin)}px` }" aria-hidden="true" />
				</div>
			</div>
		</div>
	</div>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { Icon } from 'frappe-ui'
import ResourceRowHeader from './ResourceRowHeader.vue'
import { useTaskDrawer } from '@/composables/useTaskDrawer'
import { endScheduleDrag, scheduleDrag, startScheduleDrag } from '@/composables/useScheduleDrag'
import { clockLabel, formatDuration, snap } from '@/design/schedule'
import { useBlockResize } from '@/composables/useBlockResize'
import { groupOf } from '@/design/status'

const HEADER_W = 264
// Hours never get narrower than this; on wide screens they stretch to fill the width.
const MIN_HOUR_W = 96
const LANE_H = 52
const ROW_PAD = 8

const props = defineProps({
	// People rows prepared by the page: blocks (laid out), free slots, load figures.
	rows: { type: Array, required: true },
	workday: { type: Object, required: true },
	nowMin: { type: Number, default: null },
})
const emit = defineEmits(['slot', 'move', 'resize', 'open'])

const { openTask } = useTaskDrawer()

const viewStartHour = computed(() => props.workday.start_hour - 1)
const viewEndHour = computed(() => props.workday.end_hour + 1)
const hours = computed(() => Array.from({ length: viewEndHour.value - viewStartHour.value }, (_, i) => viewStartHour.value + i))
const scrollerRef = ref(null)
const scrollerWidth = ref(0)
const hourWidth = computed(() =>
	Math.max(MIN_HOUR_W, Math.floor((scrollerWidth.value - HEADER_W) / hours.value.length)),
)
const trackWidth = computed(() => hours.value.length * hourWidth.value)

let resizeObserver = null
onMounted(() => {
	resizeObserver = new ResizeObserver(([entry]) => (scrollerWidth.value = entry.contentRect.width))
	resizeObserver.observe(scrollerRef.value)
})
onBeforeUnmount(() => resizeObserver?.disconnect())
const workStartMin = computed(() => props.workday.start_hour * 60)
const workEndMin = computed(() => props.workday.end_hour * 60)

const preview = ref(null)
const resize = useBlockResize({
	axis: 'x',
	minutesPerPixel: () => 60 / hourWidth.value,
	save: ({ item, startMin, endMin }) => emit('resize', item, startMin, endMin),
})

function startResize(event, block) {
	resize.start(event, {
		id: block.block.name,
		startMin: block.startMin,
		endMin: block.endMin,
		item: block.block,
	})
}

/** A block being resized ends where the pointer is, not where it is saved. */
function endOf(block) {
	return resize.preview?.id === block.block.name ? resize.preview.endMin : block.endMin
}

function x(minutes) {
	return ((minutes - viewStartHour.value * 60) / 60) * hourWidth.value
}

function rowHeight(row) {
	return ROW_PAD * 2 + row.lanes * LANE_H
}

function blockTone(block) {
	if (!block.task) return 'border-violet-500 bg-surface-violet-1'
	if (block.bounce_count && groupOf(block.cycle_status) === 'In Progress') return 'border-red-500 bg-surface-red-1'
	return (
		{
			'To Do': 'border-gray-400 bg-surface-gray-2',
			'In Progress': 'border-blue-500 bg-surface-blue-1',
			'In Review': 'border-amber-500 bg-surface-amber-1',
			Client: 'border-violet-500 bg-surface-violet-1',
			Done: 'border-green-500 bg-surface-green-1',
		}[groupOf(block.cycle_status)] || 'border-gray-400 bg-surface-gray-2'
	)
}

function blockTitle(block) {
	const record = block.block
	const parts = [
		record.subject || record.title,
		`${clockLabel(block.startMin)}–${clockLabel(block.endMin)}`,
		record.project_name,
		record.task ? record.cycle_status : record.activity_type,
	]
	if (block.conflict) parts.push('Overlaps another block')
	parts.push(record.locked ? 'On a submitted timesheet' : 'Drag to the backlog to take it off')
	return parts.filter(Boolean).join(' · ')
}

function onBlockDragStart(event, block, row) {
	const rect = event.currentTarget.getBoundingClientRect()
	startScheduleDrag(event, {
		block: block.block,
		fromUser: row.user,
		durationMin: block.endMin - block.startMin,
		grabOffsetMin: ((event.clientX - rect.left) / hourWidth.value) * 60,
	})
}

function onDragOver(event, row) {
	const drag = scheduleDrag.value
	if (!drag) return
	const left = event.currentTarget.getBoundingClientRect().left
	const pointerMin = viewStartHour.value * 60 + ((event.clientX - left) / hourWidth.value) * 60
	const earliest = viewStartHour.value * 60
	const latest = viewEndHour.value * 60 - drag.durationMin
	const startMin = Math.min(latest, Math.max(earliest, snap(pointerMin - drag.grabOffsetMin)))
	preview.value = { user: row.user, startMin, endMin: startMin + drag.durationMin }
}

function onDragLeave(event, row) {
	if (!event.currentTarget.contains(event.relatedTarget) && preview.value?.user === row.user) preview.value = null
}

function onDrop(row) {
	const drag = scheduleDrag.value
	const target = preview.value
	endDrag()
	if (!drag || !target || target.user !== row.user) return
	if (!drag.block?.name && !drag.task?.name) return
	emit('move', drag, row, target.startMin, target.endMin)
}

function endDrag() {
	preview.value = null
	endScheduleDrag()
}
</script>
