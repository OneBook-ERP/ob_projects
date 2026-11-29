<template>
	<div class="flex h-full min-h-0 flex-col">
		<PageHeader title="Contribution" :subtitle="subtitle">
			<template #controls>
				<TabButtons v-model="span" :options="SPANS" />
				<div class="flex items-center gap-1">
					<Button variant="ghost" icon="lucide-chevron-left" :aria-label="`Previous ${span}`" @click="shift(-1)" />
					<span class="min-w-36 text-center text-base-medium text-ink-gray-9">{{ periodLabel }}</span>
					<Button variant="ghost" icon="lucide-chevron-right" :aria-label="`Next ${span}`" :disabled="isCurrent" @click="shift(1)" />
				</div>
			</template>
			<template #actions>
				<Button icon-left="lucide-download" label="Download CSV" :disabled="!people.length" @click="download" />
			</template>
		</PageHeader>

		<div class="min-h-0 flex-1 overflow-auto">
			<ErrorState v-if="report.status === 'error'" :error="report.error" @retry="report.reload" />
			<SkeletonList v-else-if="report.status === 'loading'" :rows="6" />
			<div v-else-if="report.data" class="flex flex-col gap-4 px-4 py-4 sm:px-6">
				<section v-if="report.data.missing.length" class="flex flex-col gap-2 rounded-6 border border-outline-amber-2 bg-surface-amber-1 px-4 py-3" aria-labelledby="missing">
					<h3 id="missing" class="flex items-center gap-2 text-sm-medium text-ink-amber-6">
						<Icon icon="lucide-triangle-alert" class="size-4" />
						{{ report.data.missing.length }} client {{ report.data.missing.length === 1 ? 'project has' : 'projects have' }} hours in this period but can't be credited in full
					</h3>
					<p v-for="group in missingGroups" :key="group.reason" class="text-sm text-ink-gray-7">
						<span class="font-medium">{{ MISSING[group.reason] }}:</span>{{ " " }}
						<template v-for="(row, index) in group.rows" :key="row.project">
							<router-link :to="`/projects/${encodeURIComponent(row.project)}`" class="hover:underline">{{ row.project_name }}</router-link><span v-if="index < group.rows.length - 1">, </span>
						</template>
					</p>
				</section>

				<EmptyState v-if="!people.length" icon="lucide-chart-pie" title="Nothing credited in this period" message="Submitted hours on projects with a value, and deals won, show here." />
				<div v-else class="overflow-x-auto rounded-6 border border-outline-gray-2">
					<table class="w-full min-w-[56rem] border-separate border-spacing-0 text-base text-ink-gray-8">
						<thead>
							<tr class="text-sm text-ink-gray-5">
								<th scope="col" class="border-b border-outline-gray-2 px-3 py-2 text-left font-medium">Person</th>
								<th scope="col" class="border-b border-outline-gray-2 px-3 py-2 text-left font-medium">Roles</th>
								<th scope="col" class="border-b border-outline-gray-2 px-3 py-2 text-right font-medium">Hours</th>
								<th scope="col" class="border-b border-outline-gray-2 px-3 py-2 text-right font-medium">Contribution</th>
								<th scope="col" class="border-b border-outline-gray-2 px-3 py-2 text-right font-medium">Received</th>
								<th scope="col" class="border-b border-outline-gray-2 px-3 py-2 text-left font-medium">How they did</th>
							</tr>
						</thead>
						<tbody>
							<template v-for="person in people" :key="person.user">
								<tr class="cursor-pointer hover:bg-surface-gray-1" :aria-expanded="open.has(person.user)" @click="toggle(person.user)">
									<td class="border-b border-outline-gray-1 px-3 py-2">
										<span class="flex items-center gap-2">
											<Icon :icon="open.has(person.user) ? 'lucide-chevron-down' : 'lucide-chevron-right'" class="size-4 text-ink-gray-5" />
											<UserAvatar :person="person" />
											<span class="font-medium text-ink-gray-9">{{ person.full_name }}</span>
										</span>
									</td>
									<td class="border-b border-outline-gray-1 px-3 py-2">
										<span class="flex flex-wrap gap-1"><Chip v-for="role in person.roles" :key="role" :tone="ROLE_TONES[role]" :label="role" /></span>
									</td>
									<td class="border-b border-outline-gray-1 px-3 py-2 text-right tabular-nums">{{ hours(person.hours) }}</td>
									<td class="border-b border-outline-gray-1 px-3 py-2 text-right font-medium tabular-nums text-ink-gray-9">{{ money(person.contribution) }}</td>
									<td class="border-b border-outline-gray-1 px-3 py-2 text-right tabular-nums">{{ money(person.received) }}</td>
									<td class="border-b border-outline-gray-1 px-3 py-2 text-sm text-ink-gray-6">{{ kpiText(person.kpis) }}</td>
								</tr>
								<tr v-for="line in open.has(person.user) ? person.lines : []" :key="`${person.user}-${line.project}-${line.role}`" class="bg-surface-gray-1 text-sm">
									<td class="border-b border-outline-gray-1 py-1.5 pl-14 pr-3">
										<router-link :to="`/projects/${encodeURIComponent(line.project)}`" class="hover:underline" @click.stop>{{ line.project_name }}</router-link>
									</td>
									<td class="border-b border-outline-gray-1 px-3 py-1.5 text-ink-gray-6">{{ line.role }} · {{ line.weight }}% of {{ money(line.project_value) }}</td>
									<td class="border-b border-outline-gray-1 px-3 py-1.5 text-right tabular-nums">{{ line.hours == null ? '—' : hours(line.hours) }}</td>
									<td class="border-b border-outline-gray-1 px-3 py-1.5 text-right tabular-nums">
										{{ money(line.contribution) }} <span class="text-ink-gray-5">({{ line.share_pct }}%)</span>
									</td>
									<td class="border-b border-outline-gray-1 px-3 py-1.5 text-right tabular-nums">{{ money(line.received) }}</td>
									<td class="border-b border-outline-gray-1 px-3 py-1.5" />
								</tr>
							</template>
						</tbody>
					</table>
				</div>
				<p class="text-xs text-ink-gray-5">
					Default split {{ report.data.weights.Sales }}% Sales · {{ report.data.weights.Development }}% Development · {{ report.data.weights.Implementation }}% Implementation.
					A Development or Implementation share is the person's part of all the hours on that project in that role so far, so a month settles as the project goes on.
				</p>
			</div>
		</div>
	</div>
</template>

<script setup>
import { computed, reactive, ref } from 'vue'
import { Button, Icon, TabButtons } from 'frappe-ui'
import Chip from '@/components/ui/Chip.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import ErrorState from '@/components/ui/ErrorState.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import SkeletonList from '@/components/ui/SkeletonList.vue'
import UserAvatar from '@/components/ui/UserAvatar.vue'
import { useQuery } from '@/composables/useQuery'
import { toISODate, todayISO } from '@/design/dates'

const SPANS = [
	{ label: 'Month', value: 'month' },
	{ label: 'Quarter', value: 'quarter' },
]
const ROLE_TONES = { Sales: 'violet', Development: 'blue', Implementation: 'green' }
const MISSING = {
	no_value: 'No value — set the implementation fee on the deal, or the contract value on the project',
	no_deal: 'No won CRM deal — nobody gets the Sales share',
}

const span = ref('month')
// The period is counted back from today: 0 is this month or quarter.
const offset = ref(0)
const open = reactive(new Set())

const period = computed(() => {
	const now = new Date()
	const size = span.value === 'month' ? 1 : 3
	// Quarters are calendar ones: Jan–Mar, Apr–Jun, Jul–Sep, Oct–Dec.
	const firstMonth = span.value === 'month' ? now.getMonth() : Math.floor(now.getMonth() / 3) * 3
	const start = new Date(now.getFullYear(), firstMonth + offset.value * size, 1)
	const end = new Date(start.getFullYear(), start.getMonth() + size, 0)
	return { start: toISODate(start), end: toISODate(end), startDate: start, endDate: end }
})
const isCurrent = computed(() => offset.value >= 0)
const periodLabel = computed(() => {
	const { startDate, endDate } = period.value
	const month = (date, year) => date.toLocaleDateString(undefined, { month: 'short', ...(year ? { year: 'numeric' } : {}) })
	return span.value === 'month' ? startDate.toLocaleDateString(undefined, { month: 'long', year: 'numeric' }) : `${month(startDate)} – ${month(endDate, true)}`
})
const subtitle = computed(() => (period.value.end >= todayISO() ? 'So far this period' : 'Credited across Sales, Development and Implementation'))

const report = useQuery('ob_projects.api.contribution.get_contribution_report', () => ({ start: period.value.start, end: period.value.end }))
const people = computed(() => report.data?.people || [])
const missingGroups = computed(() =>
	Object.keys(MISSING)
		.map((reason) => ({ reason, rows: (report.data?.missing || []).filter((row) => row.reason === reason) }))
		.filter((group) => group.rows.length),
)

function shift(by) {
	offset.value = Math.min(0, offset.value + by)
	open.clear()
}

function toggle(user) {
	open.has(user) ? open.delete(user) : open.add(user)
}

function kpiText(kpis) {
	const parts = []
	if (kpis.sales) {
		parts.push(`${kpis.sales.deals_won} won`)
		if (kpis.sales.avg_days_to_win != null) parts.push(`${kpis.sales.avg_days_to_win} days lead to win`)
	}
	if (kpis.delivery) {
		const delivery = kpis.delivery
		parts.push(`${delivery.tasks_done} done`)
		if (delivery.on_time_pct != null) parts.push(`${Math.round(delivery.on_time_pct)}% on time`)
		if (delivery.sent_back) parts.push(`${delivery.sent_back} sent back`)
		if (delivery.client_rejections) parts.push(`${delivery.client_rejections} rejected by client`)
	}
	return parts.join(' · ') || '—'
}

const hours = (value) => `${Number(value || 0).toFixed(Number(value) % 1 ? 1 : 0)}h`
const money = (value) => new Intl.NumberFormat(undefined, { maximumFractionDigits: 0 }).format(value || 0)

function download() {
	const header = ['Person', 'Project', 'Role', 'Weight %', 'Project value', 'Hours', 'Share %', 'Contribution', 'Received']
	const lines = people.value.flatMap((person) =>
		person.lines.map((line) => [person.full_name, line.project_name, line.role, line.weight, line.project_value, line.hours ?? '', line.share_pct, line.contribution, line.received]),
	)
	const csv = [header, ...lines].map((line) => line.map((cell) => `"${String(cell).replace(/"/g, '""')}"`).join(',')).join('\n')
	const link = document.createElement('a')
	link.href = URL.createObjectURL(new Blob([csv], { type: 'text/csv;charset=utf-8' }))
	link.download = `ob-projects-contribution-${period.value.start}.csv`
	link.click()
	URL.revokeObjectURL(link.href)
}
</script>
