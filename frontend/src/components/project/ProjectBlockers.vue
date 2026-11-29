<template>
	<div class="rounded-6 border border-outline-gray-2">
		<header class="flex flex-wrap items-center justify-between gap-2 border-b border-outline-gray-2 px-4 py-3">
			<h3 class="text-base-semibold text-ink-gray-8">Blockers</h3>
			<span class="flex items-center gap-2">
				<span class="text-sm text-ink-gray-5">{{ openCount }} open</span>
				<Button icon-left="lucide-plus" label="Raise" @click="edit(null)" />
			</span>
		</header>

		<EmptyState
			v-if="!auto.length && !openManual.length"
			icon="lucide-circle-check"
			title="Nothing in the way"
			message="No late, sent-back or waiting work, and no blocker raised."
		/>
		<ul v-else class="divide-y divide-outline-gray-1">
			<li v-for="blocker in openManual" :key="blocker.name" class="flex items-start gap-3 px-4 py-2.5">
				<Icon icon="lucide-octagon-alert" class="mt-0.5 size-4 shrink-0 text-ink-red-7" />
				<button type="button" class="min-w-0 flex-1 text-left" @click="edit(blocker)">
					<span class="block text-base-medium text-ink-gray-9">{{ blocker.title }}</span>
					<span class="block text-sm text-ink-gray-5">
						Waiting on {{ blocker.waiting_on.toLowerCase() }} · {{ ageLabel(blocker.open_days) }}
						<template v-if="blocker.assigned"> · {{ blocker.assigned.full_name }} chasing</template>
						<template v-if="blocker.task_subject"> · {{ blocker.task_subject }}</template>
					</span>
					<span v-if="blocker.details" class="mt-1 block whitespace-pre-line text-sm text-ink-gray-7">{{ blocker.details }}</span>
				</button>
				<Button variant="ghost" icon-left="lucide-check" label="Resolve" :loading="busy === blocker.name" @click="setStatus(blocker, 'Resolved')" />
			</li>
			<li v-for="task in shownAuto" :key="task.name">
				<button
					type="button"
					class="flex w-full items-center gap-3 px-4 py-2.5 text-left hover:bg-surface-gray-1 focus-visible:bg-surface-gray-2 focus-visible:outline-none"
					@click="openTask(task.name)"
				>
					<Icon icon="lucide-square-check" class="size-4 shrink-0 text-ink-gray-5" />
					<span class="min-w-0 flex-1 truncate text-base-medium text-ink-gray-9">{{ task.subject }}</span>
					<span class="hidden shrink-0 flex-wrap justify-end gap-1 sm:flex">
						<Chip v-for="reason in task.reasons" :key="reason" :tone="reasonOf(reason).tone" :label="reasonLabel(task, reason)" :title="reasonOf(reason).hint" />
					</span>
					<Chip class="sm:hidden" :tone="reasonOf(task.reasons[0]).tone" :label="reasonLabel(task, task.reasons[0])" />
					<AvatarStack :people="task.assignees || []" :max="2" />
				</button>
			</li>
		</ul>
		<button
			v-if="auto.length > AUTO_SHOWN"
			type="button"
			class="w-full border-t border-outline-gray-1 px-4 py-2 text-left text-sm text-ink-gray-5 hover:text-ink-gray-8"
			@click="showAllAuto = !showAllAuto"
		>
			{{ showAllAuto ? 'Show fewer' : `Show ${auto.length - AUTO_SHOWN} more` }}
		</button>

		<footer v-if="resolved.length" class="border-t border-outline-gray-2">
			<button type="button" class="flex w-full items-center gap-1.5 px-4 py-2 text-sm text-ink-gray-5 hover:text-ink-gray-8" @click="showResolved = !showResolved">
				<Icon :icon="showResolved ? 'lucide-chevron-down' : 'lucide-chevron-right'" class="size-4" />
				{{ resolved.length }} resolved
			</button>
			<ul v-if="showResolved" class="divide-y divide-outline-gray-1 border-t border-outline-gray-1">
				<li v-for="blocker in resolved" :key="blocker.name" class="flex items-center gap-3 px-4 py-2">
					<Icon icon="lucide-circle-check" class="size-4 shrink-0 text-ink-green-5" />
					<span class="min-w-0 flex-1">
						<span class="block truncate text-sm text-ink-gray-7 line-through">{{ blocker.title }}</span>
						<span class="block text-xs text-ink-gray-5">Resolved {{ timeAgo(blocker.resolved_on) }}<template v-if="blocker.resolved"> by {{ blocker.resolved.full_name }}</template></span>
					</span>
					<Button variant="ghost" label="Reopen" :loading="busy === blocker.name" @click="setStatus(blocker, 'Open')" />
				</li>
			</ul>
		</footer>

		<BlockerDialog v-model="dialogOpen" :project="project" :blocker="editing" :tasks="tasks" @saved="emit('update:manual', $event)" />
	</div>
</template>

<script setup>
import { computed, ref } from 'vue'
import { Button, Icon } from 'frappe-ui'
import BlockerDialog from '@/components/project/BlockerDialog.vue'
import AvatarStack from '@/components/ui/AvatarStack.vue'
import Chip from '@/components/ui/Chip.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import { call } from '@/api'
import { useTaskDrawer } from '@/composables/useTaskDrawer'
import { timeAgo } from '@/design/dates'
import { REASONS } from '@/design/reasons'
import { showToast } from '@/utils/toast'

// Only the project page reads UAT age as a blocker; the rest share the standup's words.
const UAT_WAITING = { label: 'With client', tone: 'violet', hint: 'In UAT for days with no decision — chase the client.' }

// Enough to see what kind of trouble it is; the rest one click away.
const AUTO_SHOWN = 8

const props = defineProps({
	project: { type: String, required: true },
	auto: { type: Array, default: () => [] },
	manual: { type: Array, default: () => [] },
	tasks: { type: Array, default: () => [] },
})
const emit = defineEmits(['update:manual'])

const { openTask } = useTaskDrawer()
const dialogOpen = ref(false)
const editing = ref(null)
const busy = ref(null)
const showResolved = ref(false)
const showAllAuto = ref(false)

const openManual = computed(() => props.manual.filter((row) => row.status === 'Open'))
const resolved = computed(() => props.manual.filter((row) => row.status === 'Resolved'))
const shownAuto = computed(() => (showAllAuto.value ? props.auto : props.auto.slice(0, AUTO_SHOWN)))
const openCount = computed(() => openManual.value.length + props.auto.length)

function reasonOf(reason) {
	return reason === 'uat_waiting' ? UAT_WAITING : REASONS[reason]
}

function reasonLabel(task, reason) {
	return reason === 'uat_waiting' ? `With client ${task.uat_waiting_days}d` : REASONS[reason].label
}

function ageLabel(days) {
	return days === 0 ? 'raised today' : `open ${days} ${days === 1 ? 'day' : 'days'}`
}

function edit(blocker) {
	editing.value = blocker
	dialogOpen.value = true
}

async function setStatus(blocker, status) {
	busy.value = blocker.name
	try {
		emit('update:manual', await call('ob_projects.api.project_overview.set_blocker_status', { name: blocker.name, status }))
	} catch (error) {
		showToast({ title: "Couldn't update the blocker", text: error.message, icon: 'lucide-x', iconClasses: 'text-ink-red-7' })
	} finally {
		busy.value = null
	}
}
</script>
