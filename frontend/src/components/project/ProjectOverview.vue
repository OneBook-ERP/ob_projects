<template>
	<div class="min-h-0 flex-1 overflow-auto">
		<ErrorState v-if="overview.status === 'error'" :error="overview.error" @retry="overview.reload" />
		<SkeletonList v-else-if="overview.status === 'loading'" :rows="5" />
		<div v-else-if="data" class="mx-auto flex max-w-7xl flex-col gap-5 p-4 sm:p-6">
			<section class="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-5" aria-label="At a glance">
				<StatTile label="Health" :value="health.label" :tone="health.tone" :hint="data.project.delivery_stage || ''" />
				<StatTile label="Delivered" :value="`${data.status.done_pct}%`" :hint="`${data.status.done} of ${data.status.total} tasks done`" />
				<StatTile label="Open" :value="data.status.open" :hint="data.status.overdue ? `${data.status.overdue} overdue` : 'None overdue'" />
				<StatTile label="Hours" :value="`${timing.logged_hours}h`" :hint="hoursHint" :tone="overBudget ? 'red' : 'gray'" />
				<StatTile label="Due" :value="dueValue" :hint="dueHint" :tone="timing.days_left != null && timing.days_left < 0 ? 'red' : 'gray'" />
			</section>

			<section class="rounded-6 border border-outline-gray-2 px-4 py-3" aria-labelledby="where-work-is">
				<div class="mb-2 flex flex-wrap items-center justify-between gap-2">
					<h3 id="where-work-is" class="text-base-semibold text-ink-gray-8">Where the work is</h3>
					<ul class="flex flex-wrap gap-x-4 gap-y-1 text-sm text-ink-gray-6">
						<li v-for="group in groups" :key="group.key" class="flex items-center gap-1.5">
							<span :class="['size-2 rounded-full', group.accent]" aria-hidden="true" />
							{{ group.label }} <span class="tabular-nums text-ink-gray-9">{{ group.count }}</span>
						</li>
					</ul>
				</div>
				<div class="flex h-2 gap-0.5 overflow-hidden rounded-full bg-surface-gray-3">
					<span v-for="group in groups.filter((row) => row.count)" :key="group.key" :class="group.accent" :style="{ width: `${(group.count / data.status.total) * 100}%` }" :title="`${group.label}: ${group.count}`" />
				</div>
			</section>

			<div class="grid gap-5 lg:grid-cols-5">
				<div class="flex min-w-0 flex-col gap-5 lg:col-span-3">
					<ProjectBlockers :project="project" :auto="data.blockers" :manual="manual" :tasks="tasks" @update:manual="(rows) => (manual = rows)" />

					<section class="rounded-6 border border-outline-gray-2" aria-labelledby="recent-moves">
						<h3 id="recent-moves" class="border-b border-outline-gray-2 px-4 py-3 text-base-semibold text-ink-gray-8">Recent moves</h3>
						<EmptyState v-if="!data.activity.length" icon="lucide-activity" title="Nothing has moved yet" message="Every start, review and sign-off shows here." />
						<ul v-else class="divide-y divide-outline-gray-1">
							<li v-for="(move, index) in data.activity" :key="index">
								<button type="button" class="flex w-full items-center gap-3 px-4 py-2 text-left hover:bg-surface-gray-1" @click="openTask(move.task)">
									<UserAvatar :person="move.actor_info" />
									<span class="min-w-0 flex-1">
										<span class="block truncate text-sm text-ink-gray-9">{{ move.subject }}</span>
										<span class="block truncate text-xs text-ink-gray-5">
											{{ move.actor_info?.full_name || 'Someone' }} moved it to
											<span :class="['font-medium', statusText(move.to_status)]">{{ move.to_status }}</span>
											<template v-if="move.reason"> · “{{ move.reason }}”</template>
										</span>
									</span>
									<span class="shrink-0 text-xs text-ink-gray-5">{{ timeAgo(move.timestamp) }}</span>
								</button>
							</li>
						</ul>
					</section>
				</div>

				<div class="flex min-w-0 flex-col gap-5 lg:col-span-2">
					<section class="flex flex-col gap-3 rounded-6 border border-outline-gray-2 p-4" aria-labelledby="timing">
						<header class="flex items-baseline justify-between gap-2">
							<h3 id="timing" class="text-base-semibold text-ink-gray-8">Timing</h3>
							<span class="text-sm text-ink-gray-5">Last 12 weeks</span>
						</header>
						<div v-if="timing.estimated_hours" class="flex flex-col gap-1">
							<div class="flex justify-between text-xs text-ink-gray-6">
								<span>{{ timing.used_pct }}% of the estimate used</span>
								<span class="tabular-nums">{{ timing.logged_hours }}h / {{ timing.estimated_hours }}h</span>
							</div>
							<span class="flex h-1.5 overflow-hidden rounded-full bg-surface-gray-3">
								<span :class="overBudget ? 'bg-red-500' : 'bg-blue-500'" :style="{ width: `${Math.min(100, timing.used_pct)}%` }" />
							</span>
						</div>
						<WeeklyHours :weeks="timing.weeks" />
						<dl class="grid grid-cols-3 gap-2 border-t border-outline-gray-1 pt-3">
							<Figure label="Submitted" :value="`${timing.submitted_hours}h`" />
							<Figure label="Not yet submitted" :value="`${timing.booked_hours}h`" />
							<Figure label="Agreed" :value="timing.agreed_hours ? `${timing.agreed_hours}h` : '—'" />
						</dl>
					</section>

					<section class="rounded-6 border border-outline-gray-2" aria-labelledby="people">
						<h3 id="people" class="border-b border-outline-gray-2 px-4 py-3 text-base-semibold text-ink-gray-8">People</h3>
						<EmptyState v-if="!data.people.length" icon="lucide-users-round" title="Nobody yet" message="People show here once they hold a task or book time." />
						<ul v-else class="divide-y divide-outline-gray-1">
							<li v-for="person in data.people" :key="person.user" class="flex items-center gap-3 px-4 py-2">
								<UserAvatar :person="person" />
								<span class="min-w-0 flex-1">
									<span class="block truncate text-sm text-ink-gray-9">{{ person.full_name }}</span>
									<span class="block truncate text-xs text-ink-gray-5">
										{{ person.open_tasks }} open
										<template v-if="person.overdue"> · <span class="text-ink-red-7">{{ person.overdue }} overdue</span></template>
										<template v-if="person.last_worked"> · last worked {{ formatDate(person.last_worked) }}</template>
									</span>
								</span>
								<span class="shrink-0 text-sm tabular-nums text-ink-gray-8">{{ person.hours }}h</span>
							</li>
						</ul>
					</section>

					<section v-if="data.code" class="flex items-center gap-3 rounded-6 border border-outline-gray-2 p-4" aria-label="Code">
						<Icon icon="lucide-git-branch" class="size-5 shrink-0 text-ink-gray-5" />
						<div class="min-w-0 flex-1">
							<p class="text-sm text-ink-gray-9">
								{{ data.code.commits_this_week }} {{ data.code.commits_this_week === 1 ? 'commit' : 'commits' }} in the last 7 days
							</p>
							<p class="text-xs text-ink-gray-5">Last push {{ data.code.last_push ? timeAgo(data.code.last_push) : 'not received yet' }}</p>
						</div>
						<router-link :to="{ query: { tab: 'code' } }" class="shrink-0 text-sm text-ink-gray-7 hover:text-ink-gray-9 hover:underline">Code</router-link>
					</section>

					<section v-if="data.show_money && data.money" class="rounded-6 border border-outline-gray-2 p-4" aria-labelledby="money">
						<h3 id="money" class="mb-3 text-base-semibold text-ink-gray-8">Money</h3>
						<dl class="grid grid-cols-2 gap-3">
							<Figure label="Contract value" :value="data.money.contract_value ? money(data.money.contract_value) : 'No contract'" />
							<Figure label="Cost so far" :value="money(data.money.cost_amount)" />
							<Figure label="Billed" :value="money(data.money.billed_amount)" />
							<Figure
								label="Earned margin"
								:value="data.money.earned_margin == null ? '—' : `${money(data.money.earned_margin)}${data.money.earned_margin_pct != null ? ` (${data.money.earned_margin_pct}%)` : ''}`"
								:tone="data.money.earned_margin < 0 ? 'red' : 'gray'"
							/>
						</dl>
						<p class="mt-2 text-xs text-ink-gray-5">{{ data.money.currency }} · visible to System Managers only</p>
					</section>
				</div>
			</div>
		</div>
	</div>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { Icon } from 'frappe-ui'
import ProjectBlockers from '@/components/project/ProjectBlockers.vue'
import WeeklyHours from '@/components/project/WeeklyHours.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import ErrorState from '@/components/ui/ErrorState.vue'
import Figure from '@/components/ui/Figure.vue'
import SkeletonList from '@/components/ui/SkeletonList.vue'
import StatTile from '@/components/ui/StatTile.vue'
import UserAvatar from '@/components/ui/UserAvatar.vue'
import { useQuery } from '@/composables/useQuery'
import { useTaskDrawer } from '@/composables/useTaskDrawer'
import { formatDate, timeAgo } from '@/design/dates'
import { PROJECT_HEALTH } from '@/design/projectStatus'
import { STATUS_GROUPS, statusMeta } from '@/design/status'
import { onChange } from '@/realtime'

const props = defineProps({
	project: { type: String, required: true },
	// The board's tasks, offered when a blocker is tied to one.
	tasks: { type: Array, default: () => [] },
})

const { openTask } = useTaskDrawer()
const overview = useQuery('ob_projects.api.project_overview.get_project_overview', () => ({ project: props.project }))
onChange('task', overview.reload)
onChange('day', overview.reload)

const data = computed(() => overview.data)
const timing = computed(() => data.value.timing)
// Raised and resolved here without a refetch of the whole overview.
const manual = ref([])
watch(data, (value) => (manual.value = value?.manual_blockers || []), { immediate: true })

const health = computed(() => {
	const meta = PROJECT_HEALTH[data.value.project.health] || PROJECT_HEALTH.on_track
	return { ...meta, tone: { red: 'red', amber: 'amber', green: 'green' }[meta.tone] || 'gray' }
})
const overBudget = computed(() => timing.value.estimated_hours && timing.value.logged_hours > timing.value.estimated_hours)
const hoursHint = computed(() =>
	timing.value.estimated_hours ? `of ${timing.value.estimated_hours}h estimated (${timing.value.used_pct}%)` : 'No estimate set',
)
const dueValue = computed(() => (data.value.project.expected_end_date ? formatDate(data.value.project.expected_end_date) : '—'))
const dueHint = computed(() => {
	const days = timing.value.days_left
	if (days == null) return 'No end date set'
	if (days < 0) return `${-days} ${days === -1 ? 'day' : 'days'} late`
	return days === 0 ? 'Due today' : `${days} ${days === 1 ? 'day' : 'days'} left`
})
const groups = computed(() =>
	STATUS_GROUPS.map((group) => ({
		...group,
		count: group.statuses.reduce((sum, status) => sum + (data.value.status.by_status[status] || 0), 0),
	})),
)

function statusText(status) {
	return { red: 'text-ink-red-7', green: 'text-ink-green-5', orange: 'text-ink-amber-5', blue: 'text-ink-blue-5' }[statusMeta(status).badge] || 'text-ink-gray-8'
}

const money = (value) => (value || value === 0 ? new Intl.NumberFormat(undefined, { maximumFractionDigits: 0 }).format(value) : '—')
</script>
