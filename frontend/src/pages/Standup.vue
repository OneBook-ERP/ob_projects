<template>
	<div class="flex h-full min-h-0 flex-col">
		<PageHeader title="Standup" :subtitle="subtitle">
			<template v-if="session.is_system_manager" #controls>
				<div class="w-56 2xl:w-72">
					<Picker :model-value="person" :options="userOptions()" placeholder="Me" @update:model-value="(value) => (person = value)" />
				</div>
			</template>
		</PageHeader>

		<div class="min-h-0 flex-1 overflow-auto">
			<AsyncState :status="radar.status" :error="radar.error" :empty="!tasks.length" @retry="radar.reload">
				<template #empty>
					<EmptyState icon="lucide-circle-check" title="Clear runway" message="Nothing planned for today and nothing stuck." />
				</template>
				<div class="mx-auto flex max-w-4xl 2xl:max-w-6xl flex-col gap-6 px-4 py-5 sm:px-6">
					<section v-for="section in sections" :key="section.key" :aria-labelledby="`standup-${section.key}`">
						<header class="mb-2 flex items-baseline gap-2">
							<h2 :id="`standup-${section.key}`" class="text-base-semibold text-ink-gray-8">{{ section.title }}</h2>
							<span class="text-sm tabular-nums text-ink-gray-5">{{ section.tasks.length }}</span>
							<span class="hidden text-sm text-ink-gray-5 sm:inline">— {{ section.hint }}</span>
						</header>
						<ul class="divide-y divide-outline-gray-1 rounded-6 border border-outline-gray-2">
							<li v-for="task in section.tasks" :key="task.name">
								<button type="button" class="flex w-full flex-wrap items-center gap-x-3 gap-y-1 px-4 py-2.5 text-left hover:bg-surface-gray-1 focus-visible:bg-surface-gray-2 focus-visible:outline-none" @click="openTask(task.name)">
									<span class="min-w-0 flex-1 basis-60">
										<span class="block truncate text-base-medium text-ink-gray-9">{{ task.subject }}</span>
										<span class="mt-0.5 flex items-center gap-2 text-sm text-ink-gray-5">
											<StatusDot :status="task.cycle_status" />
											<span class="truncate">{{ task.project_name }}</span>
										</span>
									</span>
									<span class="flex flex-wrap items-center gap-1.5">
										<Chip v-for="reason in task.reasons.filter((r) => r !== section.key && r !== 'planned')" :key="reason" :tone="REASONS[reason].tone" :label="REASONS[reason].label" />
										<Chip v-if="task.planned_date" icon="lucide-calendar-clock" :label="`Planned ${formatDate(task.planned_date)}`" />
										<Chip v-if="dueInfo(task.exp_end_date)" :tone="dueInfo(task.exp_end_date).tone" icon="lucide-calendar" :label="dueInfo(task.exp_end_date).label" />
									</span>
								</button>
							</li>
						</ul>
					</section>
				</div>
			</AsyncState>
		</div>
	</div>
</template>

<script setup>
import { computed, ref } from 'vue'
import AsyncState from '@/components/ui/AsyncState.vue'
import Chip from '@/components/ui/Chip.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import Picker from '@/components/ui/Picker.vue'
import StatusDot from '@/components/ui/StatusDot.vue'
import { useTaskBoard } from '@/composables/useTaskBoard'
import { useTaskDrawer } from '@/composables/useTaskDrawer'
import { dueInfo, formatDate, todayISO } from '@/design/dates'
import { REASON_ORDER, REASONS } from '@/design/reasons'
import { useMeta, userOptions } from '@/stores/meta'
import { session } from '@/stores/session'

const { openTask } = useTaskDrawer()
if (session.is_system_manager) useMeta()

const person = ref(null)
const radar = useTaskBoard('ob_projects.api.boards.get_standup_radar', () => ({ user: person.value, date: todayISO() }))

const tasks = computed(() => radar.data || [])

// Each task is discussed once, under its most pressing reason.
const sections = computed(() =>
	REASON_ORDER.map((key) => ({
		key,
		...REASONS[key],
		tasks: tasks.value.filter((task) => task.reasons[0] === key),
	})).filter((section) => section.tasks.length),
)

const subtitle = computed(() => {
	const date = new Date().toLocaleDateString(undefined, { weekday: 'long', day: 'numeric', month: 'short' })
	if (!radar.loaded) return date
	const stuck = tasks.value.filter((task) => task.reasons[0] !== 'planned').length
	return `${date} · ${tasks.value.length} on the radar${stuck ? ` · ${stuck} need a word` : ''}`
})
</script>
