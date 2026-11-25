<template>
	<li class="flex items-center gap-3 px-3 py-2">
		<button type="button" class="min-w-0 flex-1 text-left" @click="openTask(item.name)">
			<span class="block truncate text-base-medium text-ink-gray-9">{{ item.subject }}</span>
			<span class="flex items-center gap-2 text-sm text-ink-gray-5">
				<StatusDot :status="item.cycle_status" />
				<span class="truncate">{{ item.project_name }}</span>
				<Chip v-if="item.carried_over" tone="amber" label="Carried over" />
			</span>
		</button>
		<div class="w-20">
			<FormControl v-model="item.planned_hours" type="number" min="0" step="0.5" :aria-label="`Hours for ${item.subject}`" @update:model-value="emit('change')" />
		</div>
		<span class="text-sm text-ink-gray-5">h</span>
		<Button variant="ghost" icon="lucide-x" :label="`Remove ${item.subject}`" @click="emit('remove')" />
	</li>
</template>

<script setup>
import { Button, FormControl } from 'frappe-ui'
import Chip from '@/components/ui/Chip.vue'
import StatusDot from '@/components/ui/StatusDot.vue'
import { useTaskDrawer } from '@/composables/useTaskDrawer'

defineProps({
	item: { type: Object, required: true },
})
const emit = defineEmits(['change', 'remove'])

const { openTask } = useTaskDrawer()
</script>
