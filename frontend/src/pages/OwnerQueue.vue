<template>
	<div class="p-6">
		<div v-if="!(queue.data || []).length" class="text-sm text-ink-gray-5">Nothing waiting for review.</div>
		<div
			v-for="task in queue.data || []"
			:key="task.name"
			class="mb-3 rounded border border-outline-gray-2 p-4"
		>
			<div class="flex items-center justify-between">
				<div>
					<div class="font-medium text-ink-gray-9">{{ task.subject }}</div>
					<div class="text-xs text-ink-gray-5">{{ task.cycle_status }}</div>
					<div v-if="task.last_rejection_reason" class="mt-1 text-xs text-red-600">
						Last rejection: {{ task.last_rejection_reason }}
					</div>
				</div>
				<div class="flex gap-2">
					<Button label="Approve" theme="green" variant="subtle" @click="approve(task.name)" />
					<Button label="Reject" theme="red" variant="subtle" @click="openReject(task.name)" />
				</div>
			</div>
			<div v-if="rejectingTask === task.name" class="mt-3 flex gap-2">
				<input
					v-model="rejectReason"
					type="text"
					placeholder="Reason for rejection (required)"
					class="flex-1 rounded border border-outline-gray-2 p-2 text-sm"
				/>
				<Button
					label="Confirm Reject"
					theme="red"
					variant="solid"
					:disabled="!rejectReason"
					@click="confirmReject(task.name)"
				/>
			</div>
		</div>
	</div>
</template>

<script setup>
import { ref } from 'vue'
import { Button, useCall } from 'frappe-ui'

const queue = useCall({
	url: '/api/v2/method/ob_projects.api.boards.get_owner_queue',
	method: 'GET',
	immediate: true,
})

const rejectingTask = ref(null)
const rejectReason = ref('')

function approve(taskName) {
	transition(taskName, 'UAT Queued')
}

function openReject(taskName) {
	rejectingTask.value = taskName
	rejectReason.value = ''
}

function confirmReject(taskName) {
	transition(taskName, 'Owner Rejected', rejectReason.value)
	rejectingTask.value = null
}

function transition(taskName, toStatus, reason) {
	const call = useCall({
		url: '/api/v2/method/ob_projects.api.lifecycle.transition_task',
		method: 'POST',
		params: { task_name: taskName, to_status: toStatus, reason },
		immediate: false,
		onSuccess: () => queue.fetch(),
	})
	call.fetch()
}
</script>
