<template>
	<div class="sticky left-0 z-10 flex shrink-0 flex-col justify-center gap-1.5 border-r border-outline-gray-2 bg-surface-white px-4 py-2" :style="{ width: `${width}px` }">
		<div class="flex min-w-0 items-center gap-2">
			<Avatar :image="row.user_image || undefined" :label="row.full_name" size="sm" />
			<span class="truncate text-sm font-medium text-ink-gray-9">{{ row.full_name }}</span>
			<span v-if="row.freeNow" class="ml-auto shrink-0 rounded bg-surface-green-2 px-1.5 py-0.5 text-[11px] font-medium text-ink-green-3">Free now</span>
		</div>
		<div class="flex items-center gap-2 text-xs tabular-nums text-ink-gray-6" :title="`${formatDuration(row.bookedMin)} booked of ${row.capacityMin / 60}h`">
			<span class="h-1.5 flex-1 overflow-hidden rounded-full bg-surface-gray-3">
				<span :class="['block h-full rounded-full', LOAD_BAR[tone]]" :style="{ width: `${Math.min(100, ratio * 100)}%` }" />
			</span>
			<span :class="tone === 'red' && 'font-medium text-ink-red-4'">{{ formatDuration(row.bookedMin) }} / {{ row.capacityMin / 60 }}h</span>
		</div>
		<div class="flex flex-wrap gap-1">
			<Chip :label="`${row.open_count} open`" />
			<Chip v-if="row.untimed.length" tone="blue" icon="clock-3" :label="`${row.untimed.length} any time`" :title="row.untimed.map((task) => task.subject).join('\n')" />
			<Chip v-if="row.overdue_count" tone="red" :label="`${row.overdue_count} overdue`" />
			<Chip v-if="row.bounced_count" tone="red" icon="rotate-ccw" :label="row.bounced_count" :title="`${row.bounced_count} sent back`" />
		</div>
	</div>
</template>

<script setup>
import { computed } from 'vue'
import { Avatar } from 'frappe-ui'
import Chip from '@/components/ui/Chip.vue'
import { LOAD_BAR, formatDuration, loadTone } from '@/design/schedule'

const props = defineProps({
	row: { type: Object, required: true },
	width: { type: Number, required: true },
})

const ratio = computed(() => props.row.bookedMin / props.row.capacityMin)
const tone = computed(() => loadTone(ratio.value))
</script>
