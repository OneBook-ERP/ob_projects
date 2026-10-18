<template>
	<div v-if="progress.next || progress.reached.length" class="flex flex-col gap-1.5">
		<div v-if="progress.next" class="flex items-baseline justify-between gap-2 text-sm">
			<span class="min-w-0 truncate text-ink-gray-6">
				<Icon :icon="storedIcon(progress.next.icon, 'lucide-trophy')" class="mr-1 inline size-3.5 align-[-2px] text-ink-gray-5" />
				{{ progress.next.title }}
			</span>
			<span class="shrink-0 tabular-nums text-ink-gray-5">{{ current }}/{{ progress.next.days }}</span>
		</div>
		<span v-if="progress.next" class="flex h-1.5 overflow-hidden rounded-full bg-surface-gray-3" :aria-label="`${current} of ${progress.next.days} days towards ${progress.next.title}`">
			<span class="bg-amber-500" :style="{ width: `${pct}%` }" />
		</span>
		<p v-if="progress.next?.reward" class="text-xs text-ink-gray-5">
			{{ progress.to_go }} more {{ progress.to_go === 1 ? 'day' : 'days' }} · {{ progress.next.reward }}
		</p>
		<p v-if="progress.reached.length" class="flex flex-wrap gap-1 pt-0.5">
			<Chip v-for="row in progress.reached" :key="row.name" tone="green" :icon="storedIcon(row.icon, 'lucide-trophy')" :label="row.title" />
		</p>
	</div>
</template>

<script setup>
import { storedIcon } from '@/design/icons'
import { computed } from 'vue'
import { Icon } from 'frappe-ui'
import Chip from '@/components/ui/Chip.vue'

const props = defineProps({
	progress: { type: Object, required: true },
	current: { type: Number, default: 0 },
})

const pct = computed(() => {
	const days = props.progress.next?.days || 0
	return days ? Math.min(100, Math.round((props.current / days) * 100)) : 0
})
</script>
