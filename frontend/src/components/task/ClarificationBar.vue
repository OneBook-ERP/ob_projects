<template>
	<div v-if="task.needs_clarification" class="flex flex-col gap-2 rounded-md bg-surface-amber-2 px-3 py-2.5 sm:flex-row sm:items-start" role="status">
		<Icon icon="circle-alert" class="mt-0.5 size-4 shrink-0 text-ink-amber-3" />
		<div class="min-w-0 flex-1 text-base">
			<p class="font-medium text-ink-amber-3">Needs clarification</p>
			<p class="mt-0.5 whitespace-pre-line text-ink-gray-8">
				{{ task.clarification_question || 'Sent back twice. Agree on what’s expected before another attempt.' }}
			</p>
			<p v-if="task.clarification_requested_by_info" class="mt-0.5 text-sm text-ink-gray-5">Asked by {{ task.clarification_requested_by_info.full_name }}</p>
		</div>
		<Button v-if="detail.can_edit" label="Mark clarified" icon-left="check" @click="resolveOpen = true" />
	</div>
	<Button v-else-if="detail.can_edit" variant="ghost" icon-left="lucide-circle-alert" label="Needs clarification" @click="askOpen = true" />

	<RejectDialog
		v-model:open="askOpen"
		title="Ask for clarification"
		message="The task gets flagged and the project owner and assignees are notified."
		label="What's unclear?"
		placeholder="e.g. Should exports use the zero-rated GST template?"
		confirm-label="Flag and ask"
		confirm-theme="gray"
		:shots="false"
		:saving="saving"
		@confirm="ask"
	/>
	<RejectDialog
		v-model:open="resolveOpen"
		title="Mark as clarified"
		message="Your answer is added to the activity and sent to whoever asked."
		label="Answer (optional)"
		placeholder="What was agreed?"
		confirm-label="Mark clarified"
		confirm-theme="green"
		:shots="false"
		optional
		:saving="saving"
		@confirm="resolve"
	/>
</template>

<script setup>
import { computed, ref } from 'vue'
import { showToast } from '@/utils/toast'
import { Button } from 'frappe-ui'
import Icon from '@/components/Icon.vue'
import RejectDialog from './RejectDialog.vue'
import { callForTask } from '@/api'
import { emitChange } from '@/realtime'

const props = defineProps({ detail: { type: Object, required: true } })

const task = computed(() => props.detail.task)
const askOpen = ref(false)
const resolveOpen = ref(false)
const saving = ref(false)

async function run(method, params, done) {
	saving.value = true
	try {
		await callForTask(task.value.name, method, { task_name: task.value.name, ...params })
		askOpen.value = false
		resolveOpen.value = false
		showToast({ title: done, icon: 'check' })
		emitChange('task', task.value.name)
	} catch (error) {
		showToast({ title: "Couldn't update the task", text: error.message, icon: 'x', iconClasses: 'text-ink-red-4' })
	} finally {
		saving.value = false
	}
}

function ask(question) {
	run('ob_projects.api.tasks.request_clarification', { question }, 'Flagged — the team has been asked')
}

function resolve(answer) {
	run('ob_projects.api.tasks.resolve_clarification', { answer }, 'Marked as clarified')
}
</script>
