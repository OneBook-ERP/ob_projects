<template>
	<div class="flex h-full min-h-0 flex-col">
		<PageHeader title="Review queue" :subtitle="subtitle" />

		<div class="min-h-0 flex-1 overflow-auto">
			<AsyncState :status="queue.status" :error="queue.error" :empty="!tasks.length" @retry="queue.reload">
				<template #empty>
					<EmptyState icon="lucide-circle-check" title="You're all caught up" message="Work submitted for your review on projects you own lands here." />
				</template>
				<ul class="mx-auto flex max-w-4xl 2xl:max-w-6xl flex-col gap-3 px-4 py-4 sm:px-6">
					<li
						v-for="task in tasks"
						:key="task.name"
						class="flex flex-col gap-3 rounded-6 border border-outline-gray-2 bg-surface-base p-4 sm:flex-row sm:items-start"
					>
						<button type="button" class="min-w-0 flex-1 text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3" @click="openTask(task.name)">
							<div class="flex flex-wrap items-center gap-x-2 gap-y-1 text-sm text-ink-gray-5">
								<StatusDot :status="task.cycle_status" />
								<span>·</span>
								<span>{{ task.project_name || 'No project' }}</span>
								<span>·</span>
								<span>waiting {{ timeAgo(task.modified).replace(' ago', '') }}</span>
							</div>
							<p class="mt-1 font-medium text-ink-gray-9">{{ task.subject }}</p>
							<div class="mt-2 flex flex-wrap items-center gap-1.5">
								<span v-if="task.assignees?.length" class="mr-1 flex items-center gap-1.5 text-sm text-ink-gray-6">
									<UserAvatar :person="task.assignees[0]" size="sm" />{{ task.assignees[0].full_name }}
								</span>
								<Chip v-if="task.checklist_total" :tone="task.checklist_done === task.checklist_total ? 'green' : 'amber'" icon="lucide-list-checks" :label="`${task.checklist_done}/${task.checklist_total} checklist`" />
								<Chip v-if="task.bounce_count" tone="red" icon="lucide-rotate-ccw" :label="task.bounce_count === 1 ? 'Sent back once' : `Sent back ${task.bounce_count}×`" />
								<Chip v-if="dueInfo(task.exp_end_date)" :tone="dueInfo(task.exp_end_date).tone" icon="lucide-calendar" :label="dueInfo(task.exp_end_date).label" />
							</div>
							<p v-if="task.last_rejection_reason" class="mt-2 border-l-2 border-outline-red-3 pl-2 text-base text-ink-gray-6">
								Last feedback: {{ task.last_rejection_reason }}
							</p>
						</button>
						<div class="flex shrink-0 gap-2">
							<Button theme="red" variant="subtle" label="Send back" @click="startReject(task)" />
							<Button theme="green" variant="solid" label="Approve" icon-left="lucide-check" :loading="approving === task.name" @click="approve(task)" />
						</div>
					</li>
				</ul>
			</AsyncState>
		</div>

		<RejectDialog
			v-model:open="rejectOpen"
			:message="rejecting ? `“${rejecting.subject}” goes back to ${rejecting.assignees?.[0]?.full_name || 'the assignee'}.` : ''"
			:saving="saving"
			@confirm="reject"
		/>
	</div>
</template>

<script setup>
import { computed, ref } from 'vue'
import { showToast } from '@/utils/toast'
import { Button } from 'frappe-ui'
import RejectDialog from '@/components/task/RejectDialog.vue'
import AsyncState from '@/components/ui/AsyncState.vue'
import Chip from '@/components/ui/Chip.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import StatusDot from '@/components/ui/StatusDot.vue'
import UserAvatar from '@/components/ui/UserAvatar.vue'
import { callForTask } from '@/api'
import { emitChange } from '@/realtime'
import { useTaskBoard } from '@/composables/useTaskBoard'
import { useTaskDrawer } from '@/composables/useTaskDrawer'
import { dueInfo, timeAgo } from '@/design/dates'

const { openTask } = useTaskDrawer()
const queue = useTaskBoard('ob_projects.api.boards.get_owner_queue')

const tasks = computed(() => queue.data || [])
const approving = ref(null)
const rejecting = ref(null)
const rejectOpen = ref(false)
const saving = ref(false)

const subtitle = computed(() => {
	if (!queue.loaded) return ''
	return tasks.value.length ? `${tasks.value.length} waiting for your decision` : 'Nothing waiting'
})

async function transition(task, toStatus, reason = null, attachments = []) {
	await callForTask(task.name, 'ob_projects.api.lifecycle.transition_task', {
		task_name: task.name,
		to_status: toStatus,
		reason,
		attachments,
	})
	queue.setData((rows) => rows.filter((row) => row.name !== task.name))
	emitChange('task', task.name)
}

async function approve(task) {
	approving.value = task.name
	try {
		await transition(task, 'UAT Queued')
		showToast({ title: 'Approved and sent to the client', text: task.subject, icon: 'lucide-check' })
	} catch (error) {
		showToast({ title: "Couldn't approve the task", text: error.message, icon: 'lucide-x', iconClasses: 'text-ink-red-7' })
	} finally {
		approving.value = null
	}
}

function startReject(task) {
	rejecting.value = task
	rejectOpen.value = true
}

async function reject(reason, shots = []) {
	saving.value = true
	try {
		await transition(rejecting.value, 'Owner Rejected', reason, shots)
		rejectOpen.value = false
		showToast({ title: 'Sent back to the assignee', text: rejecting.value.subject, icon: 'lucide-check' })
	} catch (error) {
		showToast({ title: "Couldn't send the task back", text: error.message, icon: 'lucide-x', iconClasses: 'text-ink-red-7' })
	} finally {
		saving.value = false
	}
}
</script>
