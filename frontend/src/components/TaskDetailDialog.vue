<template>
	<Dialog v-model="open" :options="{ size: 'lg' }">
		<template #body-title>
			<h3 class="text-lg font-semibold text-ink-gray-9">
				{{ task.doc?.subject || 'Loading…' }}
			</h3>
		</template>
		<template #body-content>
			<div v-if="task.doc" class="flex flex-col gap-3">
				<div class="flex items-center gap-2">
					<Badge :label="task.doc.cycle_status" theme="gray" variant="subtle" />
					<Badge v-if="task.doc.bounce_count" :label="`${task.doc.bounce_count} bounces`" theme="red" variant="subtle" />
				</div>
				<div v-if="task.doc.description" class="text-sm text-ink-gray-7" v-html="task.doc.description" />
				<div v-else class="text-sm text-ink-gray-5">No description.</div>
				<div v-if="task.doc.context_module || task.doc.context_doctype" class="text-xs text-ink-gray-5">
					Context: {{ [task.doc.context_module, task.doc.context_doctype, task.doc.context_record].filter(Boolean).join(' / ') }}
				</div>
				<div v-if="task.doc.last_rejection_reason" class="rounded border border-outline-gray-2 p-2 text-xs text-red-600">
					Last rejection: {{ task.doc.last_rejection_reason }}
				</div>
			</div>
			<div v-else class="text-sm text-ink-gray-5">Loading…</div>
		</template>
	</Dialog>
</template>

<script setup>
import { computed, watch } from 'vue'
import { Dialog, Badge, useDoc } from 'frappe-ui'

const props = defineProps({
	taskName: { type: String, default: null },
})

const open = defineModel('open', { type: Boolean, default: false })

const task = useDoc({
	doctype: 'Task',
	name: computed(() => props.taskName || ''),
	immediate: false,
})

watch(
	() => props.taskName,
	(name) => {
		if (name) task.reload()
	}
)
</script>
