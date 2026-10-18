<template>
	<div @click.stop @keydown.stop>
		<PeoplePicker compact :model-value="users" :disabled="saving" @update:model-value="assign" />
	</div>
</template>

<script setup>
import { computed, ref } from 'vue'
import { showToast } from '@/utils/toast'

import PeoplePicker from '@/components/ui/PeoplePicker.vue'
import { callForTask } from '@/api'
import { emitChange } from '@/realtime'

const props = defineProps({ task: { type: Object, required: true } })

const saving = ref(false)
const users = computed(() => (props.task.assignees || []).map((person) => person.user))

async function assign(next) {
	if (next.length === users.value.length && next.every((user) => users.value.includes(user))) return
	saving.value = true
	try {
		await callForTask(props.task.name, 'ob_projects.api.tasks.assign_task', { task_name: props.task.name, assignees: next })
		emitChange('task', props.task.name)
	} catch (error) {
		showToast({ title: "Couldn't change the assignees", text: error.message, icon: 'lucide-x', iconClasses: 'text-ink-red-7' })
	} finally {
		saving.value = false
	}
}
</script>
