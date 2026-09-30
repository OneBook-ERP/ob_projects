<template>
	<div class="flex h-full min-h-0 flex-col">
		<PageHeader title="Delivery pipeline" :subtitle="subtitle">
			<template #controls>
				<TeamScopeChip />
			</template>
			<template #actions>
				<Button variant="solid" icon-left="plus" label="New project" @click="openCreateProject()" />
			</template>
		</PageHeader>

		<AsyncState :status="pipeline.status" :error="pipeline.error" :empty="!projectCount" @retry="pipeline.reload">
			<template #loading>
				<SkeletonBoard />
			</template>
			<template #empty>
				<EmptyState icon="trending-up" title="No projects yet" message="Projects move through onboarding, delivery, UAT and go-live here.">
					<Button variant="solid" label="Create a project" @click="openCreateProject()" />
				</EmptyState>
			</template>
			<div class="flex min-h-0 flex-1 gap-3 overflow-x-auto px-4 py-3 sm:px-6">
				<section v-for="stage in stages" :key="stage" class="flex max-h-full w-72 shrink-0 xl:w-80 2xl:w-[22rem] flex-col rounded-lg bg-surface-gray-1" :aria-label="`${stage}, ${columns[stage].length} projects`">
					<header class="flex items-center gap-2 px-3 pb-2 pt-3">
						<h2 class="text-base font-semibold text-ink-gray-8">{{ stage }}</h2>
						<span class="ml-auto text-sm tabular-nums text-ink-gray-5">{{ columns[stage].length }}</span>
					</header>
					<Draggable
						:list="columns[stage]"
						group="ob-pipeline"
						item-key="name"
						:data-stage="stage"
						ghost-class="opacity-40"
						class="flex min-h-16 flex-1 flex-col gap-2 overflow-y-auto px-2 pb-3"
						@end="onDrop"
					>
						<template #item="{ element: project }">
							<article
								role="button"
								tabindex="0"
								class="cursor-pointer rounded-md border border-outline-gray-2 bg-surface-white p-3 shadow-sm hover:border-outline-gray-3 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-4"
								@click="openProject(project)"
								@keydown.enter="openProject(project)"
							>
								<p class="text-sm text-ink-gray-5">{{ project.customer_name || 'No client' }}</p>
								<p class="mt-0.5 font-medium leading-snug text-ink-gray-9">{{ project.project_name }}</p>
								<div class="mt-2.5 flex items-center gap-2 text-sm tabular-nums text-ink-gray-5">
									<span class="h-1.5 flex-1 overflow-hidden rounded-full bg-surface-gray-3">
										<span class="block h-full rounded-full bg-green-500" :style="{ width: `${project.task_total ? (project.task_done / project.task_total) * 100 : 0}%` }" />
									</span>
									{{ project.task_done }}/{{ project.task_total }} done
								</div>
								<div v-if="project.estimated_hours" class="mt-2 flex flex-col gap-1">
									<span class="flex h-1.5 overflow-hidden rounded-full bg-surface-gray-3" :aria-label="effortLabel(project)">
										<span :class="['block h-full', effort(project).over ? 'bg-red-500' : 'bg-blue-500']" :style="{ width: `${effort(project).loggedPct}%` }" />
										<span class="block h-full bg-blue-300" :style="{ width: `${effort(project).bookedPct}%` }" />
									</span>
									<span class="flex items-center gap-1 text-sm tabular-nums text-ink-gray-5">
										{{ effortLabel(project) }}
										<span :class="['ml-auto', effort(project).tone]">{{ effort(project).pace }}</span>
									</span>
								</div>
								<div class="mt-2 flex flex-wrap items-center gap-1">
									<Chip v-if="project.task_bounced" tone="red" icon="rotate-ccw" :label="`${project.task_bounced} sent back`" />
									<Chip v-if="project.task_in_client" tone="blue" icon="hourglass" :label="`${project.task_in_client} with client`" />
									<Chip v-if="project.expected_end_date" :tone="goLiveTone(project)" icon="calendar" :label="`Go-live ${formatDate(project.expected_end_date)}`" />
									<UserAvatar v-if="project.owner_info" :person="project.owner_info" size="sm" class="ml-auto" />
								</div>
							</article>
						</template>
					</Draggable>
				</section>
			</div>
		</AsyncState>
		<SaleDialog v-model:open="saleOpen" :project="saleProject" @saved="pipeline.reload()" />
	</div>
</template>

<script setup>
import { computed, ref } from 'vue'
import { showToast } from '@/utils/toast'
import { useRouter } from 'vue-router'
import Draggable from 'vuedraggable'
import { Button } from 'frappe-ui'
import SaleDialog from '@/components/create/SaleDialog.vue'
import AsyncState from '@/components/ui/AsyncState.vue'
import Chip from '@/components/ui/Chip.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import SkeletonBoard from '@/components/ui/SkeletonBoard.vue'
import UserAvatar from '@/components/ui/UserAvatar.vue'
import { call } from '@/api'
import { onChange } from '@/realtime'
import { openCreateProject } from '@/composables/useCreate'
import { useQuery } from '@/composables/useQuery'
import { session } from '@/stores/session'
import TeamScopeChip from '@/components/shell/TeamScopeChip.vue'
import { useTeams } from '@/stores/teams'
import { dayDiff, formatDate } from '@/design/dates'

const teams = useTeams()
const router = useRouter()
const pipeline = useQuery('ob_projects.api.boards.get_delivery_pipeline', () => ({ team: teams.current }))
onChange('project', () => pipeline.reload())
onChange('task', () => pipeline.reload())

const columns = computed(() => pipeline.data || {})
const stages = computed(() => Object.keys(columns.value))
const projectCount = computed(() => Object.values(columns.value).reduce((sum, list) => sum + list.length, 0))
const subtitle = computed(() => (pipeline.loaded ? `${projectCount.value} projects` : ''))

/**
 * Hours against the estimate. "Run rate" compares how much of the budget has
 * gone with how much of the work is done: burning faster than you are shipping
 * is the thing worth seeing on a card.
 */
function effort(project) {
	const estimate = project.estimated_hours || 0
	const logged = project.logged_hours || 0
	const booked = project.booked_hours || 0
	const loggedPct = estimate ? Math.min(100, (logged / estimate) * 100) : 0
	const bookedPct = estimate ? Math.min(100 - loggedPct, (booked / estimate) * 100) : 0
	const donePct = project.task_total ? (project.task_done / project.task_total) * 100 : 0
	const over = logged > estimate
	// No work finished yet means there is nothing to compare the burn against.
	const rate = donePct ? loggedPct / donePct : null
	let pace = 'Not started'
	let tone = 'text-ink-gray-5'
	if (over) {
		pace = `${formatHours(logged - estimate)} over`
		tone = 'font-medium text-ink-red-4'
	} else if (!logged) {
		// Without logged hours there is no burn to judge, however much is booked.
		pace = booked ? 'Nothing logged yet' : 'Not started'
	} else if (rate === null) {
		pace = 'Nothing done yet'
		tone = 'font-medium text-ink-amber-3'
	} else if (rate > 1.15) {
		pace = 'Burning fast'
		tone = 'font-medium text-ink-amber-3'
	} else if (rate < 0.85) {
		pace = 'Ahead'
		tone = 'font-medium text-ink-green-3'
	} else {
		pace = 'On pace'
	}
	return { loggedPct, bookedPct, over, pace, tone }
}

function effortLabel(project) {
	const parts = [`${formatHours(project.logged_hours || 0)} of ${formatHours(project.estimated_hours)}`]
	if (project.booked_hours) parts.push(`${formatHours(project.booked_hours)} booked`)
	return parts.join(' · ')
}

function formatHours(hours) {
	return `${Number(hours).toFixed(Number(hours) % 1 ? 1 : 0)}h`
}

function goLiveTone(project) {
	if (project.delivery_stage === 'Closed') return 'gray'
	const diff = dayDiff(project.expected_end_date)
	if (diff < 0) return 'red'
	return diff <= 14 ? 'amber' : 'gray'
}

const saleOpen = ref(false)
const saleProject = ref(null)

function openSale(project) {
	saleProject.value = project.name
	saleOpen.value = true
}

function openProject(project) {
	if (!project.customer) return
	router.push({ path: '/clients', query: { customer: project.customer, project: project.name } })
}

async function onDrop(event) {
	const project = event.item?.__draggable_context?.element
	const stage = event.to?.dataset?.stage
	if (!project || !stage || stage === event.from?.dataset?.stage) return
	try {
		await call('ob_projects.api.projects.set_delivery_stage', { project: project.name, delivery_stage: stage })
		project.delivery_stage = stage
		showToast({ title: `Moved to ${stage}`, text: project.project_name, icon: 'check' })
	} catch (error) {
		showToast({ title: "Couldn't move the project", text: error.message, icon: 'x', iconClasses: 'text-ink-red-4' })
		pipeline.reload()
	}
}
</script>
