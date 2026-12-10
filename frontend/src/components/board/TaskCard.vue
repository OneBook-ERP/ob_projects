<template>
	<article
		role="button"
		tabindex="0"
		:aria-label="`${task.subject}, ${statusText}`"
		class="group cursor-pointer rounded-5 border border-outline-gray-2 bg-surface-base p-2.5 shadow-sm transition-colors hover:border-outline-gray-3 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-4"
		@click="openTask(task.name)"
		@keydown.enter.self="openTask(task.name)"
	>
		<div class="flex items-center gap-2">
			<StatusDot :status="task.cycle_status" :for-client="forClient" />
			<span class="ml-auto shrink-0 font-mono text-xs text-ink-gray-4">{{ shortId }}</span>
		</div>

		<p class="mt-1.5 line-clamp-2 text-base-medium leading-snug text-ink-gray-9">{{ task.subject }}</p>

		<div v-if="hasChips" class="mt-2 flex flex-wrap gap-1">
			<Chip v-if="showProject && task.project_name" :label="task.customer_short_name || task.project_name" icon="lucide-briefcase" />
			<Chip v-if="!forClient && priorityOnCard(task.priority)" :tone="priorityMeta(task.priority).tone" icon="lucide-flag" :label="task.priority" />
			<Chip v-if="task.task_size" icon="lucide-timer" :label="task.task_size" :title="`Size ${sizeLabel(task.task_size)}`" />
			<Chip v-if="task.task_type" :label="task.task_type" />
			<Chip v-if="task.ob_work_nature" icon="lucide-wrench" :label="task.ob_work_nature" title="Nature of work" />
			<Chip v-if="task.ob_module" icon="lucide-layers" :label="task.ob_module" />
			<Chip v-if="task.parts_total" icon="lucide-split" :label="`${task.parts_done}/${task.parts_total} parts`" title="Split between people" />
			<Chip v-if="due" :tone="due.tone" icon="lucide-calendar" :label="due.label" :title="due.title" />
			<!-- Standup cards carry the reasons they are on the radar. -->
			<Chip v-if="task.reasons?.includes('slipped')" tone="amber" icon="lucide-history" label="Slipped" :title="REASONS.slipped.hint" />
			<Chip v-if="task.reasons?.[0] === 'planned'" icon="lucide-calendar-check" label="Today" :title="REASONS.planned.hint" />
			<Chip v-if="task.reasons?.includes('unplanned')" icon="lucide-calendar-x" label="Not planned" :title="REASONS.unplanned.hint" />
			<Tooltip v-if="task.bounce_count && !forClient" :text="bounceTooltip">
				<Chip tone="red" icon="lucide-rotate-ccw" :label="task.bounce_count === 1 ? 'Sent back once' : `Sent back ${task.bounce_count}×`" />
			</Tooltip>
			<Tooltip v-if="task.needs_clarification && !forClient" :text="task.clarification_question || 'Sent back twice — agree on the requirement first'">
				<Chip tone="amber" icon="lucide-circle-alert" label="Needs clarification" />
			</Tooltip>
		</div>

		<footer class="mt-2 flex min-h-6 items-center gap-3 text-sm tabular-nums text-ink-gray-5">
			<span v-if="task.checklist_total" class="flex items-center gap-1.5" :title="`${task.checklist_done} of ${task.checklist_total} checklist items done`">
				<Icon icon="lucide-list-checks" class="size-3.5" />
				{{ task.checklist_done }}/{{ task.checklist_total }}
				<span class="h-1 w-8 overflow-hidden rounded-full bg-surface-gray-3">
					<span
						:class="['block h-full rounded-full', checklistComplete ? 'bg-green-500' : 'bg-blue-500']"
						:style="{ width: `${(task.checklist_done / task.checklist_total) * 100}%` }"
					/>
				</span>
			</span>
			<span v-if="task.comment_count" class="flex items-center gap-1" :title="`${task.comment_count} comments`">
				<Icon icon="lucide-message-square" class="size-3.5" />{{ task.comment_count }}
			</span>
			<span v-if="task.voice_note_count" class="flex items-center gap-1" :title="`${task.voice_note_count} voice ${task.voice_note_count === 1 ? 'note' : 'notes'}`">
				<Icon icon="lucide-mic" class="size-3.5" />{{ task.voice_note_count }}
			</span>
			<span v-if="task.attachment_count" class="flex items-center gap-1" :title="`${task.attachment_count} files`">
				<Icon icon="lucide-paperclip" class="size-3.5" />{{ task.attachment_count }}
			</span>
			<div class="ml-auto flex items-center">
				<AssigneePicker v-if="editable" :task="task" />
				<AvatarStack v-else :people="task.assignees || []" />
			</div>
		</footer>
	</article>
</template>

<script setup>
import { computed } from 'vue'
import { Icon, Tooltip } from 'frappe-ui'
import Chip from '@/components/ui/Chip.vue'
import StatusDot from '@/components/ui/StatusDot.vue'
import AvatarStack from '@/components/ui/AvatarStack.vue'
import AssigneePicker from './AssigneePicker.vue'
import { useTaskDrawer } from '@/composables/useTaskDrawer'
import { dueInfo } from '@/design/dates'
import { REASONS } from '@/design/reasons'
import { priorityMeta, priorityOnCard } from '@/design/priority'
import { isDone, statusLabel } from '@/design/status'
import { sizeLabel, useMeta } from '@/stores/meta'

const props = defineProps({
	task: { type: Object, required: true },
	editable: { type: Boolean, default: false },
	showProject: { type: Boolean, default: false },
	forClient: { type: Boolean, default: false },
})

const { openTask } = useTaskDrawer()
useMeta()

const statusText = computed(() => statusLabel(props.task.cycle_status, { forClient: props.forClient }))
const shortId = computed(() => `#${String(props.task.name).split('-').pop()}`)
const due = computed(() => dueInfo(props.task.exp_end_date, { done: isDone(props.task.cycle_status) }))
const checklistComplete = computed(() => props.task.checklist_done === props.task.checklist_total)
const bounceTooltip = computed(() =>
	props.task.last_rejection_reason ? `Last feedback: ${props.task.last_rejection_reason}` : 'Sent back after review',
)
const hasChips = computed(
	() =>
		(props.showProject && props.task.project_name) ||
		props.task.task_type ||
		props.task.ob_work_nature ||
		props.task.ob_module ||
		props.task.parts_total ||
		props.task.task_size ||
		priorityOnCard(props.task.priority) ||
		due.value ||
		props.task.reasons?.length ||
		(!props.forClient && (props.task.bounce_count || props.task.needs_clarification)),
)
</script>
