<template>
	<div @click.stop @keydown.stop>
		<Autocomplete :options="userOptions()" :model-value="current?.user" placeholder="Search people" @update:model-value="assign">
			<template #target="{ togglePopover }">
				<button
					type="button"
					:aria-label="current ? `Assigned to ${current.full_name}. Change assignee` : 'Assign this task'"
					:class="[
						'flex items-center gap-1 rounded-full focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-4',
						!current && 'border border-dashed border-outline-gray-3 px-2 py-0.5 text-xs text-ink-gray-5 hover:border-outline-gray-4 hover:text-ink-gray-7',
					]"
					:disabled="saving"
					@click="togglePopover()"
				>
					<UserAvatar v-if="current" :person="current" size="sm" />
					<template v-else>
						<Icon icon="user-plus" class="size-3.5" />
						Assign
					</template>
				</button>
			</template>
		</Autocomplete>
	</div>
</template>

<script setup>
import { computed, ref } from 'vue'
import { Autocomplete, toast } from 'frappe-ui'
import Icon from '@/components/Icon.vue'
import UserAvatar from '@/components/ui/UserAvatar.vue'
import { call } from '@/api'
import { emitChange } from '@/realtime'
import { useMeta, userOptions } from '@/stores/meta'

const props = defineProps({ task: { type: Object, required: true } })

useMeta()
const saving = ref(false)
const current = computed(() => props.task.assignees?.[0] || null)

async function assign(option) {
	const assignee = option && typeof option === 'object' ? option.value : option
	if (!assignee || assignee === current.value?.user) return
	saving.value = true
	try {
		const card = await call('ob_projects.api.tasks.assign_task', { task_name: props.task.name, assignee })
		toast({ title: `Assigned to ${card.assignees?.[0]?.full_name || assignee}`, icon: 'check' })
		emitChange('task', props.task.name)
	} catch (error) {
		toast({ title: "Couldn't assign the task", text: error.message, icon: 'x', iconClasses: 'text-ink-red-4' })
	} finally {
		saving.value = false
	}
}
</script>
