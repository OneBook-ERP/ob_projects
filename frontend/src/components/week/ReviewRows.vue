<template>
	<ul class="divide-y divide-outline-gray-1">
		<li v-for="row in rows" :key="row.name">
			<button type="button" class="flex w-full items-center gap-3 px-4 py-2.5 text-left hover:bg-surface-gray-1 focus-visible:bg-surface-gray-2 focus-visible:outline-none" @click="openTask(row.name)">
				<StatusDot :status="row.cycle_status" />
				<span class="min-w-0 flex-1">
					<span class="block truncate text-base-medium text-ink-gray-9">{{ row.subject }}</span>
					<span class="block truncate text-sm text-ink-gray-5">{{ row.project_name || row.project }}</span>
				</span>
				<Chip v-if="row.carried_over" tone="amber" label="Carried over" />
				<Chip :tone="row.done ? 'green' : 'gray'" :label="row.done ? 'Done' : 'Not finished'" />
				<span class="w-28 text-right text-sm tabular-nums text-ink-gray-7">
					{{ row.booked_hours }}h<template v-if="showPlanned"> of {{ row.planned_hours }}h</template>
				</span>
			</button>
		</li>
	</ul>
</template>

<script setup>
import Chip from '@/components/ui/Chip.vue'
import StatusDot from '@/components/ui/StatusDot.vue'
import { useTaskDrawer } from '@/composables/useTaskDrawer'

defineProps({
	rows: { type: Array, required: true },
	showPlanned: { type: Boolean, default: false },
})

const { openTask } = useTaskDrawer()
</script>
