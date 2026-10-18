<template>
	<section v-if="parts.length || canSplit" class="flex flex-col gap-2">
		<div class="flex items-center justify-between">
			<h3 class="text-sm-medium uppercase tracking-wide text-ink-gray-5">
				Parts<template v-if="parts.length"> · {{ doneCount }}/{{ parts.length }} done</template>
			</h3>
			<Button
				v-if="canSplit"
				variant="ghost"
				icon-left="lucide-split"
				label="Split by assignee"
				:loading="working"
				@click="split"
			/>
			<PeoplePicker
				v-else-if="parts.length && editable"
				class="w-44"
				:model-value="[]"
				placeholder="Add a part"
				@update:model-value="(users) => addFor(users.at(-1))"
			/>
		</div>

		<p v-if="canSplit" class="text-base text-ink-gray-5">
			{{ assigneeCount }} people are on this. Splitting gives each of them a part to schedule and finish, and keeps
			one review for the whole thing.
		</p>

		<ul v-if="parts.length" class="flex flex-col divide-y divide-outline-gray-1 rounded-5 border border-outline-gray-2">
			<li v-for="part in parts" :key="part.name" class="flex flex-wrap items-center gap-2 px-3 py-2">
				<StatusDot :status="part.cycle_status" />
				<button type="button" class="min-w-0 flex-1 truncate text-left text-base text-ink-gray-9 hover:underline" @click="openTask(part.name)">
					{{ part.assignees?.[0]?.full_name || part.subject }}
				</button>
				<Chip :label="part.cycle_status" />
				<Chip v-if="part.booked_minutes" icon="lucide-timer" :label="formatDuration(part.booked_minutes)" />
				<Button
					v-if="editable && part.is_open && !part.booked_minutes"
					variant="ghost"
					icon="lucide-x"
					:label="`Remove ${part.assignees?.[0]?.full_name || part.subject}`"
					@click="remove(part)"
				/>
			</li>
		</ul>
	</section>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { Button } from 'frappe-ui'
import Chip from '@/components/ui/Chip.vue'
import PeoplePicker from '@/components/ui/PeoplePicker.vue'
import StatusDot from '@/components/ui/StatusDot.vue'
import { call } from '@/api'
import { showToast } from '@/utils/toast'
import { emitChange } from '@/realtime'
import { useQuery } from '@/composables/useQuery'
import { useTaskDrawer } from '@/composables/useTaskDrawer'
import { formatDuration } from '@/design/schedule'

const props = defineProps({ detail: { type: Object, required: true } })

const { openTask } = useTaskDrawer()
const working = ref(false)

const task = computed(() => props.detail.task)
const editable = computed(() => props.detail.can_edit)
const assigneeCount = computed(() => (task.value.assignees || []).length)

const query = useQuery('ob_projects.api.parts.get_parts', () => ({ task_name: task.value.name }))
const parts = computed(() => query.data || [])
const doneCount = computed(() => parts.value.filter((part) => !part.is_open).length)
// Splitting is offered while several people share one task and nobody has a part yet.
const canSplit = computed(() => editable.value && !parts.value.length && !task.value.parent_task && assigneeCount.value > 1)

watch(() => task.value.name, () => query.reload())

async function run(method, params, message) {
	working.value = true
	try {
		query.setData(await call(method, params))
		emitChange('task', task.value.name)
		showToast({ title: message, icon: 'lucide-check' })
	} catch (error) {
		showToast({ title: "Couldn't change the parts", text: error.message, icon: 'lucide-x', iconClasses: 'text-ink-red-7' })
	} finally {
		working.value = false
	}
}

function split() {
	return run('ob_projects.api.parts.split_task', { task_name: task.value.name }, 'Split into parts')
}

function addFor(user) {
	if (user) run('ob_projects.api.parts.add_part', { task_name: task.value.name, user }, 'Part added')
}

function remove(part) {
	return run('ob_projects.api.parts.remove_part', { name: part.name }, 'Part removed')
}
</script>
