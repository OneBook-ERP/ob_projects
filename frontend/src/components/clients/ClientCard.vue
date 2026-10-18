<template>
	<button
		type="button"
		class="flex h-full w-full flex-col gap-3 rounded-6 border border-outline-gray-2 bg-surface-base p-4 text-left transition-colors hover:border-outline-gray-3 hover:bg-surface-gray-1 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
	>
		<span class="flex items-start gap-2">
			<Avatar :label="client.customer_name" size="lg" shape="square" />
			<span class="min-w-0 flex-1">
				<span class="flex items-center gap-1.5">
					<span class="truncate text-base-semibold text-ink-gray-9">{{ client.customer_name }}</span>
					<Chip v-if="client.short_name" :label="client.short_name" />
				</span>
				<span class="block text-sm tabular-nums text-ink-gray-5">{{ summary }}</span>
			</span>
			<Chip v-bind="CLIENT_STATUS[client.status]" />
		</span>

		<span v-if="shown.length" class="flex flex-col gap-1">
			<span v-for="project in shown" :key="project.name" class="flex items-center gap-2 text-sm">
				<span :class="['size-1.5 shrink-0 rounded-full', DOT_CLASSES[PROJECT_HEALTH[project.health].tone]]" :aria-label="PROJECT_HEALTH[project.health].label" />
				<span class="truncate text-ink-gray-7">{{ project.project_name }}</span>
				<span class="ml-auto shrink-0 text-ink-gray-5">{{ project.delivery_stage }}</span>
			</span>
			<span v-if="hidden" class="text-sm text-ink-gray-5">+{{ hidden }} more</span>
		</span>

		<span class="mt-auto flex flex-wrap items-center gap-1.5">
			<Chip v-if="client.projects_overdue" tone="red" icon="lucide-calendar-x" :label="`${client.projects_overdue} overdue`" />
			<Chip v-if="client.tasks_with_client" tone="violet" icon="lucide-hourglass" :label="`${client.tasks_with_client} with client`" />
			<Chip v-if="client.next_go_live" icon="lucide-calendar" :label="`Go-live ${formatDate(client.next_go_live)}`" />
			<AvatarStack v-if="client.owners.length" :people="client.owners" class="ml-auto" />
		</span>
	</button>
</template>

<script setup>
import { computed } from 'vue'
import { Avatar } from 'frappe-ui'
import AvatarStack from '@/components/ui/AvatarStack.vue'
import Chip from '@/components/ui/Chip.vue'
import { formatDate } from '@/design/dates'
import { CLIENT_STATUS, PROJECT_HEALTH } from '@/design/projectStatus'

const props = defineProps({ client: { type: Object, required: true } })

const DOT_CLASSES = { red: 'bg-red-500', amber: 'bg-amber-500', violet: 'bg-violet-500', green: 'bg-green-500', gray: 'bg-gray-400', blue: 'bg-blue-500' }
const LIMIT = 3

// Running projects first: a client's closed work is history.
const ordered = computed(() => [...props.client.projects].sort((a, b) => (a.health === 'closed') - (b.health === 'closed')))
const shown = computed(() => ordered.value.slice(0, LIMIT))
const hidden = computed(() => ordered.value.length - shown.value.length)

const summary = computed(() => {
	const { projects, projects_running: running, tasks_open: open } = props.client
	if (!projects.length) return 'No projects yet'
	return `${running} of ${projects.length} projects running · ${open} open tasks`
})
</script>
