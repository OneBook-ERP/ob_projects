<template>
	<div class="rounded-6 border border-outline-gray-2">
		<header class="flex items-center justify-between border-b border-outline-gray-2 px-4 py-3">
			<h3 class="text-base-semibold text-ink-gray-8">Stuck work</h3>
			<span class="text-sm text-ink-gray-5">
				<template v-if="total > tasks.length">{{ tasks.length }} of {{ total }} shown</template>
				<template v-else>{{ total }} {{ total === 1 ? 'task' : 'tasks' }}</template>
			</span>
		</header>

		<EmptyState v-if="!tasks.length" icon="lucide-circle-check" title="Nothing stuck" message="No task sent back twice, left in review or slipped." />
		<ul v-else class="divide-y divide-outline-gray-1">
			<li v-for="task in tasks" :key="task.name">
				<button
					type="button"
					class="flex w-full items-center gap-3 px-4 py-2.5 text-left hover:bg-surface-gray-1 focus-visible:bg-surface-gray-2 focus-visible:outline-none"
					@click="openTask(task.name)"
				>
					<span class="min-w-0 flex-1">
						<span class="block truncate text-base-medium text-ink-gray-9">{{ task.subject }}</span>
						<span class="block truncate text-sm text-ink-gray-5">{{ task.customer_name || task.project_name }}</span>
					</span>
					<span class="hidden shrink-0 flex-wrap justify-end gap-1 sm:flex">
						<Chip v-for="reason in task.reasons" :key="reason" :tone="REASONS[reason].tone" :label="REASONS[reason].label" :title="REASONS[reason].hint" />
					</span>
					<Chip class="sm:hidden" :tone="REASONS[task.reasons[0]].tone" :label="REASONS[task.reasons[0]].label" />
					<AvatarStack :people="task.assignees || []" :max="2" />
				</button>
			</li>
		</ul>
	</div>
</template>

<script setup>
import AvatarStack from '@/components/ui/AvatarStack.vue'
import Chip from '@/components/ui/Chip.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import { useTaskDrawer } from '@/composables/useTaskDrawer'
import { REASONS } from '@/design/reasons'

defineProps({
	tasks: { type: Array, required: true },
	total: { type: Number, default: 0 },
})

const { openTask } = useTaskDrawer()
</script>
