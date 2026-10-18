<template>
	<div class="flex h-full min-h-0 flex-col">
		<PageHeader title="Approvals" :subtitle="subtitle" />

		<div class="min-h-0 flex-1 overflow-auto">
			<AsyncState :status="queue.status" :error="queue.error" :empty="!entries.length" @retry="queue.reload">
				<template #empty>
					<EmptyState icon="lucide-clipboard-check" title="Nothing waiting for your approval" message="When the team finishes a piece of work, it comes here for you to check and approve." />
				</template>
				<ul class="mx-auto flex max-w-3xl 2xl:max-w-5xl flex-col gap-3 px-4 py-4 sm:px-6">
					<li v-for="entry in entries" :key="entry.name" class="flex flex-col gap-3 rounded-6 border border-outline-gray-2 bg-surface-base p-4">
						<div class="min-w-0">
							<p class="text-sm text-ink-gray-5">
								{{ entry.project_name }} · ready {{ timeAgo(entry.creation) }}
							</p>
							<p class="mt-1 font-medium text-ink-gray-9">{{ entry.subject }}</p>
							<div class="mt-2 flex flex-wrap gap-1.5">
								<Chip v-if="entry.task_type" :label="entry.task_type" />
								<Chip v-if="entry.checklist_total" tone="green" icon="lucide-list-checks" :label="`${entry.checklist_done}/${entry.checklist_total} checks done by the team`" />
							</div>
						</div>
						<div class="flex flex-wrap items-center gap-2">
							<Button variant="ghost" label="View details" icon-left="lucide-eye" @click="openTask(entry.task)" />
							<div class="ml-auto flex gap-2">
								<Button theme="red" variant="subtle" label="Request changes" @click="startReject(entry)" />
								<Button theme="green" variant="solid" label="Approve" icon-left="lucide-check" :loading="approving === entry.name" @click="respond(entry, 'Approved')" />
							</div>
						</div>
					</li>
				</ul>
			</AsyncState>
		</div>

		<RejectDialog
			v-model:open="rejectOpen"
			title="Request changes"
			message="Your feedback goes straight to the team working on this."
			placeholder="What's wrong, and what should it do instead?"
			confirm-label="Send feedback"
			:saving="saving"
			@confirm="(comment, shots) => respond(rejecting, 'Rejected', comment, shots)"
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
import { callForTask } from '@/api'
import { emitChange } from '@/realtime'
import { useTaskBoard } from '@/composables/useTaskBoard'
import { useTaskDrawer } from '@/composables/useTaskDrawer'
import { timeAgo } from '@/design/dates'
import { session } from '@/stores/session'

const { openTask } = useTaskDrawer()
const queue = useTaskBoard('ob_projects.api.boards.get_uat_queue', () => ({ customer: session.customer }))

const entries = computed(() => queue.data || [])
const approving = ref(null)
const rejecting = ref(null)
const rejectOpen = ref(false)
const saving = ref(false)

const subtitle = computed(() => {
	if (!queue.loaded) return ''
	return entries.value.length ? `${entries.value.length} waiting for you` : 'All caught up'
})

function startReject(entry) {
	rejecting.value = entry
	rejectOpen.value = true
}

async function respond(entry, decision, comment = null, shots = []) {
	decision === 'Approved' ? (approving.value = entry.name) : (saving.value = true)
	try {
		await callForTask(entry.task, 'ob_projects.api.uat.respond_to_uat', {
			name: entry.name,
			client_decision: decision,
			client_comment: comment,
			attachments: shots,
		})
		queue.setData((rows) => rows.filter((row) => row.name !== entry.name))
		rejectOpen.value = false
		emitChange('task', entry.task)
		showToast({ title: decision === 'Approved' ? 'Approved — thank you' : 'Feedback sent to the team', text: entry.subject, icon: 'lucide-check' })
	} catch (error) {
		showToast({ title: "Couldn't record your decision", text: error.message, icon: 'lucide-x', iconClasses: 'text-ink-red-7' })
	} finally {
		approving.value = null
		saving.value = false
	}
}
</script>
