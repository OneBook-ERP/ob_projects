<template>
	<div class="flex h-full min-h-0 flex-col">
		<PageHeader title="Modules" :subtitle="subtitle">
			<template #controls>
				<div class="w-56 2xl:w-72">
					<Picker :model-value="customer" :options="customerOptions()" placeholder="All clients" @update:model-value="(value) => setScope({ customer: value, project: null })" />
				</div>
				<div class="w-56 2xl:w-72">
					<Picker :model-value="project" :options="projectOptions(customer)" placeholder="All projects" @update:model-value="(value) => setScope({ project: value })" />
				</div>
				<Button v-if="customer || project" variant="ghost" icon-left="lucide-x" label="Clear scope" @click="setScope({ customer: null, project: null })" />
			</template>
		</PageHeader>

		<AsyncState :status="progress.status" :error="progress.error" :empty="!rows.length" @retry="progress.reload">
			<template #loading>
				<SkeletonList :rows="6" />
			</template>
			<template #empty>
				<EmptyState icon="lucide-layers" title="No module work yet" message="Give tasks a module and their progress shows up here.">
					<Button label="Manage modules" @click="$router.push({ path: '/settings', query: { section: 'modules' } })" />
				</EmptyState>
			</template>

			<div class="grid min-h-0 flex-1 grid-rows-[minmax(0,1fr)_auto] lg:grid-cols-[minmax(0,26rem)_minmax(0,1fr)] 2xl:grid-cols-[minmax(0,32rem)_minmax(0,1fr)] lg:grid-rows-1">
				<ul class="min-h-0 overflow-y-auto border-b border-outline-gray-2 p-3 lg:border-b-0 lg:border-r">
					<li v-for="row in rows" :key="row.key">
						<button
							type="button"
							:aria-pressed="selected === row.key"
							:class="[
								'mb-2 w-full rounded-6 border px-3 py-2.5 text-left transition-colors',
								selected === row.key ? 'border-outline-gray-4 bg-surface-gray-2' : 'border-outline-gray-2 hover:bg-surface-gray-1',
							]"
							@click="selected = row.key"
						>
							<span class="flex items-baseline gap-2">
								<span class="min-w-0 flex-1 truncate text-base-medium text-ink-gray-9">{{ row.label }}</span>
								<span class="text-sm tabular-nums text-ink-gray-5">{{ row.done }}/{{ row.total }}</span>
								<span class="w-10 text-right text-sm-medium tabular-nums text-ink-gray-7">{{ row.done_pct }}%</span>
							</span>
							<span class="mt-2 flex h-2 overflow-hidden rounded-full bg-surface-gray-3" :aria-label="`${row.done_pct}% done`">
								<span class="bg-green-500" :style="{ width: `${pct(row.done, row.total)}%` }" />
								<span class="bg-violet-500" :style="{ width: `${pct(row.with_client, row.total)}%` }" />
								<span class="bg-amber-500" :style="{ width: `${pct(row.in_review, row.total)}%` }" />
								<span class="bg-blue-500" :style="{ width: `${pct(row.in_progress, row.total)}%` }" />
							</span>
							<span class="mt-2 flex flex-wrap gap-1">
								<Chip v-if="row.in_progress" icon="lucide-play" :label="`${row.in_progress} in progress`" />
								<Chip v-if="row.in_review" tone="amber" icon="lucide-eye" :label="`${row.in_review} in review`" />
								<Chip v-if="row.with_client" tone="violet" icon="lucide-send" :label="`${row.with_client} with client`" />
								<Chip v-if="row.not_started" icon="lucide-circle-dashed" :label="`${row.not_started} not started`" />
								<Chip v-if="row.blocked" tone="red" icon="lucide-circle-alert" :label="`${row.blocked} blocked`" />
								<Chip v-if="row.overdue" tone="red" icon="lucide-calendar" :label="`${row.overdue} overdue`" />
							</span>
						</button>
					</li>
				</ul>

				<section class="flex min-h-0 flex-col" aria-label="Module tasks">
					<header class="flex flex-wrap items-center gap-2 border-b border-outline-gray-2 px-4 py-2.5 sm:px-6">
						<h2 class="text-base-semibold text-ink-gray-8">{{ selectedRow?.label || 'Pick a module' }}</h2>
						<p v-if="selectedRow?.description" class="min-w-0 flex-1 truncate text-sm text-ink-gray-5">{{ selectedRow.description }}</p>
						<Button
							v-if="selectedRow && selectedRow.key !== NO_MODULE"
							icon-left="lucide-square-check"
							label="Open in My Tasks"
							@click="$router.push({ path: '/my-tasks' })"
						/>
					</header>
					<AsyncState :status="tasks.status" :error="tasks.error" :empty="!taskRows.length" @retry="tasks.reload">
						<template #loading>
							<SkeletonList :rows="5" />
						</template>
						<template #empty>
							<EmptyState icon="lucide-square-check" title="No tasks in this module" message="Tasks filed under this module show up here." />
						</template>
						<div class="min-h-0 flex-1 overflow-auto">
							<TaskListView :tasks="taskRows" show-project />
						</div>
					</AsyncState>
				</section>
			</div>
		</AsyncState>
	</div>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Button } from 'frappe-ui'
import TaskListView from '@/components/board/TaskListView.vue'
import AsyncState from '@/components/ui/AsyncState.vue'
import Chip from '@/components/ui/Chip.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import Picker from '@/components/ui/Picker.vue'
import SkeletonList from '@/components/ui/SkeletonList.vue'
import { onChange } from '@/realtime'
import { useQuery } from '@/composables/useQuery'
import { customerOptions, projectOptions, useMeta } from '@/stores/meta'

const NO_MODULE = '__none__'

const route = useRoute()
const router = useRouter()
useMeta()

const customer = computed(() => route.query.customer || null)
const project = computed(() => route.query.project || null)
const selected = ref(null)

const progress = useQuery('ob_projects.api.modules.get_module_progress', () => ({
	customer: customer.value,
	project: project.value,
}))
const rows = computed(() => progress.data || [])

const tasks = useQuery(
	'ob_projects.api.modules.get_module_tasks',
	() => ({ module: selected.value, customer: customer.value, project: project.value }),
	{ enabled: () => Boolean(selected.value) },
)
const taskRows = computed(() => tasks.data || [])
const selectedRow = computed(() => rows.value.find((row) => row.key === selected.value) || null)

onChange('task', () => {
	progress.reload()
	tasks.reload()
})

// Always land on a module: the first one, or the one that survived a scope change.
watch(rows, (list) => {
	if (!list.length) return
	if (!list.some((row) => row.key === selected.value)) selected.value = list[0].key
})

const subtitle = computed(() => {
	if (!progress.loaded) return ''
	const total = rows.value.reduce((sum, row) => sum + row.total, 0)
	const done = rows.value.reduce((sum, row) => sum + row.done, 0)
	const open = rows.value.reduce((sum, row) => sum + row.open, 0)
	return `${rows.value.length} modules · ${total} tasks · ${done} done · ${open} open`
})

function pct(part, total) {
	return total ? (part / total) * 100 : 0
}

function setScope(changes) {
	const query = { ...route.query, ...changes }
	for (const key of Object.keys(query)) {
		if (!query[key]) delete query[key]
	}
	router.replace({ path: '/modules', query })
}
</script>
