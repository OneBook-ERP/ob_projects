<template>
	<div class="rounded-6 border border-outline-gray-2">
		<header class="flex flex-wrap items-center justify-between gap-2 border-b border-outline-gray-2 px-4 py-3">
			<h3 class="text-base-semibold text-ink-gray-8">Clients</h3>
			<span class="flex gap-1.5">
				<Chip v-for="(count, health) in healthCounts" :key="health" :tone="HEALTH[health].tone" :label="`${count} ${HEALTH[health].label.toLowerCase()}`" />
			</span>
		</header>

		<EmptyState v-if="!clients.length" icon="lucide-building-2" title="No open client projects" message="Clients show here once they have an open project." />
		<ul v-else class="grid gap-px bg-outline-gray-1 md:grid-cols-2 2xl:grid-cols-3">
			<li v-for="client in clients" :key="client.customer" class="bg-surface-base">
				<router-link
					:to="{ path: '/clients', query: { customer: client.customer } }"
					class="flex h-full flex-col gap-3 p-4 hover:bg-surface-gray-1 focus-visible:bg-surface-gray-2 focus-visible:outline-none"
				>
					<header class="flex items-start gap-2">
						<span class="min-w-0 flex-1">
							<span class="block truncate text-base-semibold text-ink-gray-9">{{ client.customer_name }}</span>
							<span class="block truncate text-xs text-ink-gray-5">
								{{ client.projects.length }} {{ client.projects.length === 1 ? 'project' : 'projects' }}
								<template v-if="client.last_activity"> · last moved {{ timeAgo(client.last_activity) }}</template>
							</span>
						</span>
						<Chip :tone="HEALTH[client.health].tone" :label="HEALTH[client.health].label" :title="healthWhy(client)" />
					</header>

					<div class="flex flex-col gap-1">
						<div class="flex justify-between text-xs text-ink-gray-6">
							<span>{{ client.done_pct }}% delivered</span>
							<span class="tabular-nums">{{ client.tasks_open }} open of {{ client.tasks_total }}</span>
						</div>
						<span class="flex h-1.5 overflow-hidden rounded-full bg-surface-gray-3">
							<span class="bg-green-500" :style="{ width: `${client.done_pct}%` }" />
						</span>
					</div>

					<dl class="grid grid-cols-4 gap-2">
						<Figure label="Overdue" :value="client.overdue" :tone="client.overdue ? 'red' : 'gray'" />
						<Figure label="Sent back" :value="client.sent_back" :tone="client.sent_back ? 'amber' : 'gray'" />
						<Figure label="In review" :value="client.in_review" />
						<Figure label="With client" :value="client.uat_waiting" :tone="client.uat_oldest_days > 7 ? 'amber' : 'gray'" />
					</dl>

					<ul class="flex flex-col gap-1 border-t border-outline-gray-1 pt-3 text-sm">
						<li v-if="client.uat_waiting" class="flex justify-between gap-2">
							<span class="text-ink-gray-5">Oldest UAT waiting</span>
							<span :class="['tabular-nums', client.uat_oldest_days > 7 ? 'text-ink-amber-5' : 'text-ink-gray-8']">{{ days(client.uat_oldest_days) }}</span>
						</li>
						<li class="flex justify-between gap-2">
							<span class="text-ink-gray-5">Client turnaround</span>
							<span class="tabular-nums text-ink-gray-8">{{ client.client_turnaround_hours == null ? '—' : duration(client.client_turnaround_hours) }}</span>
						</li>
						<li class="flex justify-between gap-2">
							<span class="text-ink-gray-5">Rejected in UAT</span>
							<span :class="['tabular-nums', client.rejection_pct >= 20 ? 'text-ink-red-7' : 'text-ink-gray-8']">
								<template v-if="client.rejection_pct == null">—</template>
								<template v-else>{{ client.rejection_pct }}% <span class="text-ink-gray-5">({{ client.client_rejected }} of {{ client.client_approved + client.client_rejected }})</span></template>
							</span>
						</li>
						<li class="flex justify-between gap-2">
							<span class="text-ink-gray-5">Hours</span>
							<span :class="['tabular-nums', overBudget(client) ? 'text-ink-red-7' : 'text-ink-gray-8']">
								{{ client.logged_hours }}h<template v-if="client.estimated_hours"> of {{ client.estimated_hours }}h</template>
							</span>
						</li>
						<template v-if="showMoney && client.money">
							<li class="flex justify-between gap-2">
								<span class="text-ink-gray-5">Contract · cost</span>
								<span class="tabular-nums text-ink-gray-8">{{ client.money.contract_value ? money(client.money.contract_value) : 'No contract' }} · {{ money(client.money.cost_amount) }}</span>
							</li>
							<li class="flex justify-between gap-2">
								<span class="text-ink-gray-5">Earned margin</span>
								<span :class="['tabular-nums', client.money.earned_margin < 0 ? 'text-ink-red-7' : 'text-ink-gray-8']">
									{{ money(client.money.earned_margin) }}<template v-if="client.money.earned_margin_pct != null"> ({{ client.money.earned_margin_pct }}%)</template>
								</span>
							</li>
						</template>
					</ul>
				</router-link>
			</li>
		</ul>
	</div>
</template>

<script setup>
import { computed } from 'vue'
import Chip from '@/components/ui/Chip.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import Figure from '@/components/ui/Figure.vue'
import { timeAgo } from '@/design/dates'

const props = defineProps({
	clients: { type: Array, required: true },
	showMoney: { type: Boolean, default: false },
})

const HEALTH = {
	behind: { label: 'Behind', tone: 'red' },
	at_risk: { label: 'At risk', tone: 'amber' },
	on_track: { label: 'On track', tone: 'green' },
}
const WHY = {
	over_budget: 'a project has used more hours than estimated',
	many_overdue: 'several tasks are past their due date',
	overdue: 'a task is past its due date',
	burning_fast: 'hours are going faster than work is delivered',
	no_progress: 'hours are going in with nothing delivered yet',
}

const healthCounts = computed(() => {
	const counts = {}
	for (const client of props.clients) counts[client.health] = (counts[client.health] || 0) + 1
	return counts
})

function healthWhy(client) {
	if (!client.health_reasons.length) return 'Nothing overdue and no project running over its hours'
	return `${HEALTH[client.health].label}: ${client.health_reasons.map((reason) => WHY[reason]).join('; ')}`
}

function overBudget(client) {
	return client.estimated_hours && client.logged_hours > client.estimated_hours
}

function days(count) {
	return count === 0 ? 'today' : `${count} ${count === 1 ? 'day' : 'days'}`
}

function duration(hours) {
	return hours < 24 ? `${Math.round(hours)}h` : `${Math.round((hours / 24) * 10) / 10} days`
}

const money = (value) => (value || value === 0 ? new Intl.NumberFormat(undefined, { maximumFractionDigits: 0 }).format(value) : '—')
</script>
