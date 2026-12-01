<template>
	<div class="flex flex-wrap items-center gap-2">
		<template v-if="detail.is_internal">
			<Button
				v-for="action in detail.transitions"
				:key="action.to_status"
				v-bind="buttonStyle(action)"
				:label="action.label"
				:loading="busy === action.to_status"
				@click="run(action)"
			/>
			<template v-if="ownerCanDecide">
				<Button
					theme="green"
					variant="solid"
					label="Approve for the client"
					icon-left="lucide-check"
					:loading="busy === 'Approved'"
					@click="respond('Approved')"
				/>
				<Button theme="red" variant="subtle" label="Client asked for changes" @click="clientRejectOpen = true" />
			</template>
			<p v-if="!detail.transitions.length && !ownerCanDecide && hint" class="text-sm text-ink-gray-5">{{ hint }}</p>
		</template>

		<template v-else-if="clientCanDecide">
			<Button theme="green" variant="solid" label="Approve" icon-left="lucide-check" :loading="busy === 'Approved'" @click="respond('Approved')" />
			<Button theme="red" variant="subtle" label="Request changes" @click="clientRejectOpen = true" />
		</template>

		<RejectDialog
			v-model:open="rejectOpen"
			:saving="busy === pendingAction?.to_status"
			@confirm="(reason, shots) => run(pendingAction, reason, shots)"
		/>
		<RejectDialog
			v-model:open="clientRejectOpen"
			:title="detail.is_internal ? 'What did the client ask for?' : 'Request changes'"
			:message="detail.is_internal
				? 'This goes back to the assignee as the client\'s feedback, noted as recorded by you.'
				: 'Your feedback goes straight to the team working on this.'"
			placeholder="What's wrong, and what should it do instead?"
			confirm-label="Send feedback"
			:saving="busy === 'Rejected'"
			@confirm="(comment, shots) => respond('Rejected', comment, shots)"
		/>
	</div>
</template>

<script setup>
import { computed, ref } from 'vue'
import { showToast } from '@/utils/toast'
import { Button } from 'frappe-ui'
import RejectDialog from './RejectDialog.vue'
import { callForTask } from '@/api'
import { emitChange } from '@/realtime'
import { timeAgo } from '@/design/dates'
import { track } from '@/utils/analytics'
import { startWork } from '@/utils/startWork'

const STARTABLE = ['Created', 'Assigned']

const props = defineProps({ detail: { type: Object, required: true } })

const busy = ref(null)
const rejectOpen = ref(false)
const clientRejectOpen = ref(false)
const pendingAction = ref(null)

const task = computed(() => props.detail.task)
const awaitingClient = computed(
	() => props.detail.uat?.client_decision === 'Pending' && ['UAT Queued', 'Client Review'].includes(task.value.cycle_status),
)
const clientCanDecide = computed(() => awaitingClient.value)
// Plenty of clients answer by mail or on a call; the owner records what they said.
const ownerCanDecide = computed(() => awaitingClient.value && props.detail.can_decide_for_client)

const hint = computed(() => {
	const status = task.value.cycle_status
	if (status === 'Created') return 'Assign someone to get this started.'
	if (['Submitted for Review', 'Owner Review'].includes(status)) return 'Waiting for the project owner to review.'
	if (['UAT Queued', 'Client Review'].includes(status)) {
		const since = props.detail.uat?.creation ? ` · sent ${timeAgo(props.detail.uat.creation)}` : ''
		return `Waiting for ${task.value.customer_name || 'the client'} to approve${since}.`
	}
	if (status === 'Client Approved') return 'Approved by the client. The project owner can close it.'
	if (status === 'Closed') return 'Closed.'
	return ''
})

function buttonStyle(action) {
	if (action.tone === 'success') return { theme: 'green', variant: 'solid' }
	if (action.tone === 'danger') return { theme: 'red', variant: 'subtle' }
	return { variant: 'solid' }
}

async function run(action, reason = null, shots = []) {
	if (action.requires_reason && !reason) {
		pendingAction.value = action
		rejectOpen.value = true
		return
	}
	busy.value = action.to_status
	try {
		if (action.to_status === 'In Progress' && STARTABLE.includes(task.value.cycle_status)) {
			const status = await startWork(task.value.name)
			track('task_transitioned', { from_status: task.value.cycle_status, to_status: status, via: 'button' })
			return
		}
		const status = await callForTask(task.value.name, 'ob_projects.api.lifecycle.transition_task', {
			task_name: task.value.name,
			to_status: action.to_status,
			reason,
			attachments: shots,
		})
		rejectOpen.value = false
		showToast({ title: action.requires_reason ? 'Sent back to the assignee' : `Moved to ${status}`, icon: 'lucide-check' })
		track('task_transitioned', { from_status: task.value.cycle_status, to_status: status, via: 'button' })
		emitChange('task', task.value.name)
	} catch (error) {
		showToast({ title: "Couldn't update the task", text: error.message, icon: 'lucide-x', iconClasses: 'text-ink-red-7' })
	} finally {
		busy.value = null
	}
}

async function respond(decision, comment = null, shots = []) {
	busy.value = decision
	try {
		await callForTask(task.value.name, 'ob_projects.api.uat.respond_to_uat', {
			name: props.detail.uat.name,
			client_decision: decision,
			client_comment: comment,
			attachments: shots,
		})
		clientRejectOpen.value = false
		showToast({
			title: props.detail.is_internal
				? `Recorded for ${task.value.customer_name || 'the client'}`
				: decision === 'Approved'
					? 'Approved — thank you'
					: 'Feedback sent to the team',
			icon: 'lucide-check',
		})
		track('client_uat_decision', { decision, recorded_by_owner: props.detail.is_internal })
		emitChange('task', task.value.name)
	} catch (error) {
		showToast({ title: "Couldn't record your decision", text: error.message, icon: 'lucide-x', iconClasses: 'text-ink-red-7' })
	} finally {
		busy.value = null
	}
}
</script>
