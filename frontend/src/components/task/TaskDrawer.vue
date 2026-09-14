<template>
	<Teleport to="body">
		<Transition enter-active-class="transition-opacity duration-150" enter-from-class="opacity-0" leave-active-class="transition-opacity duration-150" leave-to-class="opacity-0">
			<div v-if="taskName" class="fixed inset-0 z-30 bg-black/20" aria-hidden="true" @click="closeTask" />
		</Transition>
		<Transition
			enter-active-class="motion-safe:transition-transform motion-safe:duration-200 ease-out"
			enter-from-class="translate-x-full"
			leave-active-class="motion-safe:transition-transform motion-safe:duration-150 ease-in"
			leave-to-class="translate-x-full"
		>
			<aside
				v-if="taskName"
				ref="panelRef"
				role="dialog"
				aria-modal="true"
				:aria-label="current?.task.subject || 'Task details'"
				tabindex="-1"
				class="fixed inset-y-0 right-0 z-40 flex w-full flex-col bg-surface-white shadow-2xl focus:outline-none sm:w-[36rem]"
				@keydown.esc="closeTask"
			>
				<div v-if="!current" class="flex items-center justify-end border-b border-outline-gray-2 px-4 py-3">
					<Button variant="ghost" icon="x" aria-label="Close task" @click="closeTask" />
				</div>
				<ErrorState v-if="!current && detail.error" :error="detail.error" title="This task didn't open" @retry="detail.reload" />
				<SkeletonList v-else-if="!current" :rows="4" />

				<template v-else>
					<header class="flex items-start gap-3 border-b border-outline-gray-2 px-5 pb-4 pt-4">
						<div class="min-w-0 flex-1">
							<p class="truncate text-xs text-ink-gray-5">
								{{ breadcrumb }}<span class="font-mono"> · {{ current.task.name }}</span>
							</p>
							<input
								v-if="current.can_edit"
								v-model="subjectDraft"
								class="mt-1 w-full rounded border border-transparent bg-transparent px-1 py-0.5 -ml-1 text-lg font-semibold text-ink-gray-9 hover:border-outline-gray-2 focus:border-outline-gray-3 focus:ring-0"
								aria-label="Task subject"
								@keydown.enter.prevent="$event.target.blur()"
								@blur="saveSubject"
							/>
							<h2 v-else class="mt-1 text-lg font-semibold text-ink-gray-9">{{ current.task.subject }}</h2>
							<div class="mt-2 flex flex-wrap items-center gap-1.5">
								<Badge :theme="statusMeta(current.task.cycle_status).badge" variant="subtle" :label="statusLabel(current.task.cycle_status, { forClient: !current.is_internal })" />
								<Chip v-if="due" :tone="due.tone" icon="calendar" :label="due.label" />
								<Chip v-if="current.is_internal && current.task.bounce_count" tone="red" icon="rotate-ccw" :label="current.task.bounce_count === 1 ? 'Sent back once' : `Sent back ${current.task.bounce_count}×`" />
								<Chip v-if="current.is_internal && current.task.needs_clarification" tone="amber" icon="circle-alert" label="Needs clarification" />
							</div>
						</div>
						<Button variant="ghost" icon="x" aria-label="Close task" @click="closeTask" />
					</header>

					<div class="border-b border-outline-gray-2 px-5 py-3">
						<TransitionBar :detail="current" />
					</div>

					<nav role="tablist" class="flex gap-1 overflow-x-auto border-b border-outline-gray-2 px-3" aria-label="Task sections">
						<button
							v-for="tab in tabs"
							:id="`task-tab-${tab.key}`"
							:key="tab.key"
							type="button"
							role="tab"
							:aria-selected="activeTab === tab.key"
							:aria-controls="`task-panel-${tab.key}`"
							:class="[
								'-mb-px whitespace-nowrap border-b-2 px-2.5 py-2.5 text-sm transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3',
								activeTab === tab.key ? 'border-ink-gray-9 font-medium text-ink-gray-9' : 'border-transparent text-ink-gray-5 hover:text-ink-gray-8',
							]"
							@click="activeTab = tab.key"
						>
							{{ tab.label }}<span v-if="tab.count" class="ml-1.5 tabular-nums text-ink-gray-4">{{ tab.count }}</span>
						</button>
					</nav>

					<div :id="`task-panel-${activeTab}`" role="tabpanel" :aria-labelledby="`task-tab-${activeTab}`" class="min-h-0 flex-1 overflow-y-auto px-5 py-5">
						<OverviewFields v-if="activeTab === 'overview'" :detail="current" />
						<ChecklistEditor v-else-if="activeTab === 'checklist'" :task-name="current.task.name" :items="current.checklist" :editable="current.can_edit" />
						<ActivityFeed v-else-if="activeTab === 'activity'" :detail="current" />
						<FilesPanel v-else-if="activeTab === 'files'" :detail="current" />
					</div>
				</template>
			</aside>
		</Transition>
	</Teleport>
</template>

<script setup>
import { computed, nextTick, ref, watch } from 'vue'
import { Badge, Button, toast } from 'frappe-ui'
import Chip from '@/components/ui/Chip.vue'
import ErrorState from '@/components/ui/ErrorState.vue'
import SkeletonList from '@/components/ui/SkeletonList.vue'
import ActivityFeed from './ActivityFeed.vue'
import ChecklistEditor from './ChecklistEditor.vue'
import FilesPanel from './FilesPanel.vue'
import OverviewFields from './OverviewFields.vue'
import TransitionBar from './TransitionBar.vue'
import { call } from '@/api'
import { emitChange, onChange } from '@/realtime'
import { useQuery } from '@/composables/useQuery'
import { useTaskDrawer } from '@/composables/useTaskDrawer'
import { dueInfo } from '@/design/dates'
import { isDone, statusLabel, statusMeta } from '@/design/status'

const { taskName, closeTask } = useTaskDrawer()

const detail = useQuery('ob_projects.api.tasks.get_task_detail', () => ({ task_name: taskName.value }), {
	enabled: () => Boolean(taskName.value),
})
onChange('task', (name) => {
	if (taskName.value && (!name || name === taskName.value)) detail.reload()
})

// Never show the previous task's data while the next one loads.
const current = computed(() => (detail.data?.task?.name === taskName.value ? detail.data : null))

const panelRef = ref(null)
const activeTab = ref('overview')
const subjectDraft = ref('')

watch(taskName, async (name, previous) => {
	if (!name) return
	if (!previous) activeTab.value = 'overview'
	await nextTick()
	panelRef.value?.focus()
})

watch(
	() => current.value?.task.subject,
	(subject) => (subjectDraft.value = subject || ''),
	{ immediate: true },
)

const breadcrumb = computed(() =>
	[current.value?.task.customer_name, current.value?.task.project_name].filter(Boolean).join(' / ') || 'No project',
)
const due = computed(() => dueInfo(current.value?.task.exp_end_date, { done: isDone(current.value?.task.cycle_status) }))

const tabs = computed(() => {
	const data = current.value
	const doneCount = data.checklist.filter((item) => item.is_complete).length
	return [
		{ key: 'overview', label: 'Overview' },
		{ key: 'checklist', label: 'Checklist', count: data.checklist.length ? `${doneCount}/${data.checklist.length}` : '' },
		{ key: 'activity', label: 'Activity', count: data.comments.length || '' },
		...(data.is_internal ? [{ key: 'files', label: 'Files', count: data.attachments.length || '' }] : []),
	]
})

async function saveSubject() {
	const subject = subjectDraft.value.trim()
	const task = current.value?.task
	if (!task || subject === task.subject) return
	if (!subject) {
		subjectDraft.value = task.subject
		return
	}
	try {
		await call('ob_projects.api.tasks.update_task', { task_name: task.name, fields: { subject } })
		emitChange('task', task.name)
	} catch (error) {
		subjectDraft.value = task.subject
		toast({ title: "Couldn't rename the task", text: error.message, icon: 'x', iconClasses: 'text-ink-red-4' })
	}
}
</script>
