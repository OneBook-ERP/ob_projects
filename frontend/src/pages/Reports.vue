<template>
	<div class="flex h-full min-h-0 flex-col">
		<PageHeader title="Reports" :subtitle="subtitle">
			<template #controls>
				<TabButtons v-model="prefs.report" :options="REPORTS" />
				<template v-if="prefs.report !== 'delivery'">
					<div class="flex items-center gap-1">
						<DatePicker :model-value="range.start" label="" @change="(value) => setRange({ start: value })" />
						<span class="text-sm text-ink-gray-5">to</span>
						<DatePicker :model-value="range.end" label="" @change="(value) => setRange({ end: value })" />
					</div>
					<Dropdown :options="periodOptions">
						<Button label="Period" icon-left="lucide-calendar" />
					</Dropdown>
				</template>
				<div v-if="prefs.report === 'tasks'" class="w-44">
					<Picker v-model="prefs.flag" :options="FLAG_OPTIONS" placeholder="Anything odd" />
				</div>
				<div v-if="prefs.report !== 'people'" class="w-48">
					<Picker v-model="prefs.project" :options="projectOptions()" placeholder="All projects" />
				</div>
			</template>
			<template #actions>
				<Button icon-left="lucide-download" label="Download CSV" :disabled="!rows.length" @click="download" />
			</template>
		</PageHeader>

		<AsyncState :status="report.status" :error="report.error" :empty="!rows.length" @retry="report.reload">
			<template #loading>
				<SkeletonList :rows="6" />
			</template>
			<template #empty>
				<EmptyState icon="lucide-chart-gantt" title="Nothing to report yet" :message="emptyMessage" />
			</template>

			<div class="min-h-0 flex-1 overflow-auto px-4 py-3 sm:px-6">
				<table class="w-full min-w-[60rem] border-separate border-spacing-0 text-base text-ink-gray-8">
					<thead>
						<tr>
							<th
								v-for="column in columns"
								:key="column.key"
								scope="col"
								:class="['sticky top-0 z-10 border-b border-outline-gray-2 bg-surface-base px-3 py-2 text-sm font-medium text-ink-gray-5', column.numeric ? 'text-right' : 'text-left']"
							>
								{{ column.label }}
							</th>
						</tr>
					</thead>
					<tbody>
						<tr v-for="row in rows" :key="row.name || row.user" class="hover:bg-surface-gray-1">
							<td
								v-for="column in columns"
								:key="column.key"
								:class="['border-b border-outline-gray-1 px-3 py-2 text-ink-gray-8', column.numeric ? 'text-right tabular-nums' : '']"
							>
								<span v-if="!column.chips">{{ column.render ? column.render(row) : row[column.key] }}</span>
								<span v-else class="flex flex-wrap justify-end gap-1">
									<Chip v-for="chip in column.chips(row)" :key="chip.label" :tone="chip.tone" :label="chip.label" />
								</span>
							</td>
						</tr>
					</tbody>
				</table>
			</div>
		</AsyncState>
	</div>
</template>

<script setup>
import { computed, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Button, DatePicker, Dropdown, TabButtons } from 'frappe-ui'
import AsyncState from '@/components/ui/AsyncState.vue'
import Chip from '@/components/ui/Chip.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import Picker from '@/components/ui/Picker.vue'
import SkeletonList from '@/components/ui/SkeletonList.vue'
import { useQuery } from '@/composables/useQuery'
import { useViewPrefs } from '@/composables/useViewPrefs'
import { addDays, formatDate, todayISO } from '@/design/dates'
import { projectOptions, useMeta } from '@/stores/meta'

const REPORTS = [
	{ label: 'Delivery', value: 'delivery' },
	{ label: 'People', value: 'people' },
	{ label: 'Tasks', value: 'tasks' },
]
const FLAG_OPTIONS = [
	{ label: 'Took far longer', value: 'over_run' },
	{ label: 'Took far less', value: 'under_run' },
	{ label: 'Reworked', value: 'reworked' },
	{ label: 'Untouched a week', value: 'stalled' },
	{ label: 'No size', value: 'no_size' },
	{ label: 'Overdue', value: 'overdue' },
]
const VERDICTS = {
	delivered: { label: 'Delivered', tone: 'green' },
	on_pace: { label: 'On pace', tone: 'green' },
	ahead: { label: 'Ahead', tone: 'green' },
	burning_fast: { label: 'Burning fast', tone: 'amber' },
	over_budget: { label: 'Over budget', tone: 'red' },
	no_progress: { label: 'Nothing delivered yet', tone: 'amber' },
	not_started: { label: 'Not started', tone: 'gray' },
	no_estimate: { label: 'No estimate', tone: 'gray' },
}
const FLAGS = {
	over_run: { label: 'Over-run', tone: 'red' },
	under_run: { label: 'Under-run', tone: 'blue' },
	reworked: { label: 'Reworked', tone: 'amber' },
	stalled: { label: 'Stalled', tone: 'amber' },
	no_size: { label: 'No size', tone: 'gray' },
	overdue: { label: 'Overdue', tone: 'red' },
}

useMeta()
const prefs = useViewPrefs('reports', {
	report: 'delivery',
	project: null,
	flag: null,
	start: addDays(todayISO(), -13),
	end: todayISO(),
})

// The sidebar links each report by `?report=`; the tabs write it back so the two agree.
const route = useRoute()
const router = useRouter()
watch(
	() => route.query.report,
	(report) => {
		if (REPORTS.some((option) => option.value === report)) prefs.report = report
		else router.replace({ query: { ...route.query, report: prefs.report } })
	},
	{ immediate: true },
)
watch(
	() => prefs.report,
	(report) => report !== route.query.report && router.replace({ query: { ...route.query, report } }),
)

const range = computed(() => ({ start: prefs.start, end: prefs.end }))

const report = useQuery(
	() =>
		({
			delivery: 'ob_projects.api.reports.get_delivery_report',
			people: 'ob_projects.api.reports.get_people_report',
			tasks: 'ob_projects.api.reports.get_task_report',
		})[prefs.report],
	() => {
		if (prefs.report === 'delivery') return {}
		if (prefs.report === 'people') return { start: prefs.start, end: prefs.end }
		return { start: prefs.start, end: prefs.end, project: prefs.project, flag: prefs.flag }
	},
)

const rows = computed(() => {
	// While the next report loads, the previous one's data is still here — and the
	// three have different shapes. Anything that isn't this tab's list is nothing.
	const list = prefs.report === 'people' ? report.data?.people : report.data
	if (!Array.isArray(list)) return []
	if (prefs.report === 'delivery' && prefs.project) return list.filter((row) => row.name === prefs.project)
	return list
})

const hours = (value) => (value || value === 0 ? `${Number(value).toFixed(Number(value) % 1 ? 1 : 0)}h` : '—')
const money = (value) => (value || value === 0 ? new Intl.NumberFormat(undefined, { maximumFractionDigits: 0 }).format(value) : '—')
const percent = (value) => (value || value === 0 ? `${Math.round(value)}%` : '—')

const COLUMNS = {
	delivery: [
		{ key: 'project_name', label: 'Project' },
		{ key: 'customer_name', label: 'Client' },
		{ key: 'delivery_stage', label: 'Stage' },
		{ key: 'go_live', label: 'Go-live', render: (row) => (row.expected_end_date ? formatDate(row.expected_end_date) : '—') },
		{ key: 'done', label: 'Delivered', numeric: true, render: (row) => `${row.tasks_done}/${row.tasks_total} · ${percent(row.done_pct)}` },
		{ key: 'estimated_hours', label: 'Planned', numeric: true, render: (row) => hours(row.estimated_hours) },
		{ key: 'logged_hours', label: 'Logged', numeric: true, render: (row) => hours(row.logged_hours) },
		{ key: 'booked_hours', label: 'Booked', numeric: true, render: (row) => hours(row.booked_hours) },
		{ key: 'variance_hours', label: 'Variance', numeric: true, render: (row) => (row.variance_hours === null ? '—' : `${row.variance_hours > 0 ? '+' : ''}${hours(row.variance_hours)}`) },
		{ key: 'contract_value', label: 'Sold for', numeric: true, render: (row) => money(row.contract_value) },
		{ key: 'cost_amount', label: 'Cost', numeric: true, render: (row) => money(row.cost_amount) },
		{ key: 'earned_amount', label: 'Earned', numeric: true, render: (row) => money(row.earned_amount) },
		{ key: 'earned_margin', label: 'Margin', numeric: true, render: (row) => (row.earned_margin === null ? '—' : `${money(row.earned_margin)}${row.earned_margin_pct === null ? '' : ` · ${Math.round(row.earned_margin_pct)}%`}`) },
		{ key: 'review_hours', label: 'Review wait', numeric: true, render: (row) => hours(row.review_hours) },
		{ key: 'client_hours', label: 'Client wait', numeric: true, render: (row) => hours(row.client_hours) },
		{
			key: 'verdict',
			label: 'Read',
			numeric: true,
			chips: (row) => [
				VERDICTS[row.verdict] || { label: row.verdict, tone: 'gray' },
				...(row.sent_back ? [{ label: `${row.sent_back} sent back`, tone: 'red' }] : []),
				...(row.overdue ? [{ label: `${row.overdue} overdue`, tone: 'red' }] : []),
			],
		},
	],
	people: [
		{ key: 'full_name', label: 'Person' },
		{ key: 'capacity_hours', label: 'Capacity', numeric: true, render: (row) => hours(row.capacity_hours) },
		{ key: 'logged_hours', label: 'Logged', numeric: true, render: (row) => hours(row.logged_hours) },
		{ key: 'billable_hours', label: 'Billable', numeric: true, render: (row) => hours(row.billable_hours) },
		{ key: 'booked_hours', label: 'Booked', numeric: true, render: (row) => hours(row.booked_hours) },
		{ key: 'utilisation', label: 'Utilisation', numeric: true, render: (row) => percent(row.utilisation) },
		{ key: 'days_worked', label: 'Days worked', numeric: true },
		{ key: 'days_unsubmitted', label: 'Not submitted', numeric: true },
		{ key: 'cost_rate', label: 'Cost/hour', numeric: true, render: (row) => money(row.cost_rate) },
		{ key: 'cost_amount', label: 'Cost', numeric: true, render: (row) => money(row.cost_amount) },
		{ key: 'value_amount', label: 'Value', numeric: true, render: (row) => money(row.value_amount) },
		{ key: 'tasks_closed', label: 'Closed', numeric: true },
		{ key: 'tasks_sent_back', label: 'Sent back', numeric: true },
	],
	tasks: [
		{ key: 'subject', label: 'Task' },
		{ key: 'project_name', label: 'Project' },
		{ key: 'people', label: 'Who', render: (row) => (row.people || []).map((person) => person?.full_name).filter(Boolean).join(', ') || '—' },
		{ key: 'cycle_status', label: 'Status' },
		{ key: 'expected_hours', label: 'Size', numeric: true, render: (row) => hours(row.expected_hours) },
		{ key: 'logged_hours', label: 'Logged', numeric: true, render: (row) => hours(row.logged_hours) },
		{ key: 'ratio', label: 'Against size', numeric: true, render: (row) => (row.ratio ? `${row.ratio}×` : '—') },
		{ key: 'cost_amount', label: 'Cost', numeric: true, render: (row) => money(row.cost_amount) },
		{ key: 'margin_amount', label: 'Margin', numeric: true, render: (row) => money(row.margin_amount) },
		{ key: 'sittings', label: 'Sittings', numeric: true },
		{ key: 'days_spread', label: 'Over days', numeric: true },
		{ key: 'flags', label: 'What stands out', numeric: true, chips: (row) => row.flags.map((flag) => FLAGS[flag] || { label: flag, tone: 'gray' }) },
	],
}

const columns = computed(() => COLUMNS[prefs.report])

const subtitle = computed(() => {
	if (!report.loaded) return ''
	if (prefs.report === 'delivery') return `${rows.value.length} projects`
	const period = `${formatDate(prefs.start)} – ${formatDate(prefs.end)}`
	return prefs.report === 'people'
		? `${rows.value.length} people · ${period} · ${report.data?.working_days ?? 0} working days`
		: `${rows.value.length} tasks · ${period}`
})

const emptyMessage = computed(() =>
	prefs.report === 'delivery'
		? 'Projects show here once they exist.'
		: 'Nothing was worked on in this period, or nothing matches the filter.',
)

const periodOptions = computed(() =>
	[
		['This week', 0],
		['Last 14 days', 13],
		['Last 30 days', 29],
		['Last 90 days', 89],
	].map(([label, days]) => ({
		label,
		onClick: () => setRange({ start: addDays(todayISO(), -days), end: todayISO() }),
	})),
)

function setRange({ start, end }) {
	if (start) prefs.start = start
	if (end) prefs.end = end
}

function download() {
	const header = columns.value.map((column) => column.label)
	const lines = rows.value.map((row) =>
		columns.value.map((column) => {
			if (column.chips) return column.chips(row).map((chip) => chip.label).join('; ')
			const value = column.render ? column.render(row) : row[column.key]
			return value === null || value === undefined ? '' : String(value)
		}),
	)
	const csv = [header, ...lines]
		.map((line) => line.map((cell) => `"${String(cell).replace(/"/g, '""')}"`).join(','))
		.join('\n')
	const link = document.createElement('a')
	link.href = URL.createObjectURL(new Blob([csv], { type: 'text/csv;charset=utf-8' }))
	link.download = `ob-projects-${prefs.report}-${todayISO()}.csv`
	link.click()
	URL.revokeObjectURL(link.href)
}
</script>
