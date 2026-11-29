<template>
	<div class="h-full overflow-auto">
		<div class="mx-auto flex max-w-5xl 2xl:max-w-7xl flex-col gap-8 px-4 py-6 sm:px-6">
			<header class="flex flex-wrap items-end justify-between gap-3">
				<div>
					<p class="text-base text-ink-gray-5">{{ todayLabel }}</p>
					<h1 class="text-3xl-semibold text-ink-gray-9">{{ greeting }}, {{ firstName }}</h1>
				</div>
				<Button variant="solid" icon-left="lucide-plus" label="New task" @click="openCreateTask({ assignee: session.user })" />
			</header>

			<ErrorState v-if="summary.status === 'error'" :error="summary.error" @retry="summary.reload" />
			<template v-else>
				<section aria-label="Your numbers" class="grid grid-cols-2 gap-3 lg:grid-cols-4">
					<StatTile label="Planned for today" :value="stat('due_today')" :hint="completionHint" to="/my-day" />
					<StatTile label="Past their plan date" :value="stat('overdue')" :tone="summary.data?.overdue ? 'red' : 'gray'" hint="Planned earlier, not closed" to="/standup" />
					<StatTile label="Awaiting your review" :value="stat('awaiting_my_review')" :tone="summary.data?.awaiting_my_review ? 'amber' : 'gray'" hint="On projects you own" to="/owner-queue" />
					<StatTile label="With clients" :value="stat('waiting_on_client')" hint="Your tasks in UAT" to="/my-tasks" />
				</section>

				<StreakCard v-if="streaks.data" :data="streaks.data" />

				<section class="grid gap-3 lg:grid-cols-[minmax(0,1fr)_18rem] 2xl:grid-cols-[minmax(0,1fr)_24rem]">
					<div class="rounded-6 border border-outline-gray-2">
						<header class="flex items-center justify-between border-b border-outline-gray-2 px-4 py-3">
							<h2 class="text-base-semibold text-ink-gray-8">Needs your attention</h2>
							<router-link to="/standup" class="text-sm text-ink-gray-5 hover:text-ink-gray-8">Open standup →</router-link>
						</header>
						<SkeletonList v-if="radar.status === 'loading'" :rows="3" />
						<EmptyState v-else-if="!attention.length" icon="lucide-circle-check" title="Nothing stuck" message="No sent-back, overdue or slipped tasks." />
						<ul v-else class="divide-y divide-outline-gray-1">
							<li v-for="task in attention" :key="task.name">
								<button type="button" class="flex w-full items-center gap-3 px-4 py-2.5 text-left hover:bg-surface-gray-1 focus-visible:bg-surface-gray-2 focus-visible:outline-none" @click="openTask(task.name)">
									<span :class="['size-2 shrink-0 rounded-full', statusMeta(task.cycle_status).dot]" aria-hidden="true" />
									<span class="min-w-0 flex-1">
										<span class="block truncate text-base-medium text-ink-gray-9">{{ task.subject }}</span>
										<span class="block truncate text-sm text-ink-gray-5">{{ task.project_name }}</span>
									</span>
									<Chip :tone="REASONS[task.reasons[0]].tone" :label="REASONS[task.reasons[0]].label" />
								</button>
							</li>
						</ul>
					</div>

					<div class="flex flex-col gap-3 rounded-6 border border-outline-gray-2 p-4">
						<h2 class="text-base-semibold text-ink-gray-8">Shipped for review</h2>
						<p class="text-4xl-semibold tabular-nums text-ink-gray-9">
							{{ trendTotal }}
							<span class="text-base text-ink-gray-5">in 14 days</span>
						</p>
						<Sparkline class="text-ink-blue-5" :values="trend.map((day) => day.count)" :label="`Tasks submitted for review per day over the last 14 days, ${trendTotal} in total`" />
						<div class="flex justify-between text-xs text-ink-gray-4">
							<span>{{ trend.length ? formatDate(trend[0].date) : '' }}</span>
							<span>Today</span>
						</div>
						<p v-if="summary.data?.bounced" class="text-sm text-ink-red-7">{{ summary.data.bounced }} of your open tasks were sent back.</p>
					</div>
				</section>
			</template>

			<ManagerDashboard v-if="session.can_manage" />
		</div>
	</div>
</template>

<script setup>
import { computed } from 'vue'
import { Button } from 'frappe-ui'
import Chip from '@/components/ui/Chip.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import ErrorState from '@/components/ui/ErrorState.vue'
import SkeletonList from '@/components/ui/SkeletonList.vue'
import ManagerDashboard from '@/components/home/ManagerDashboard.vue'
import StreakCard from '@/components/home/StreakCard.vue'
import Sparkline from '@/components/ui/Sparkline.vue'
import StatTile from '@/components/ui/StatTile.vue'
import { onChange } from '@/realtime'
import { openCreateTask } from '@/composables/useCreate'
import { useQuery } from '@/composables/useQuery'
import { useTaskDrawer } from '@/composables/useTaskDrawer'
import { formatDate } from '@/design/dates'
import { CALM_REASONS, REASONS } from '@/design/reasons'
import { statusMeta } from '@/design/status'
import { session } from '@/stores/session'

const { openTask } = useTaskDrawer()
const summary = useQuery('ob_projects.api.boards.get_home_summary')
const radar = useQuery('ob_projects.api.boards.get_standup_radar')
const streaks = useQuery('ob_projects.api.streaks.get_streaks')
onChange('task', () => {
	summary.reload()
	radar.reload()
	streaks.reload()
})
onChange('day', streaks.reload)

const firstName = computed(() => (session.full_name || '').split(' ')[0])
const greeting = computed(() => {
	const hour = new Date().getHours()
	return hour < 12 ? 'Good morning' : hour < 17 ? 'Good afternoon' : 'Good evening'
})
const todayLabel = new Date().toLocaleDateString(undefined, { weekday: 'long', day: 'numeric', month: 'long' })

function stat(key) {
	return summary.data ? summary.data[key] : '–'
}

const completionHint = computed(() => {
	const data = summary.data
	if (!data || !(data.due_today + data.completed_today)) return 'Nothing planned'
	return `${data.completed_today} closed · ${data.completion_pct}% done`
})

const attention = computed(() => (radar.data || []).filter((task) => !CALM_REASONS.includes(task.reasons[0])).slice(0, 6))
const trend = computed(() => summary.data?.submitted_trend || [])
const trendTotal = computed(() => trend.value.reduce((sum, day) => sum + day.count, 0))
</script>
