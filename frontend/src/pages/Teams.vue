<template>
	<div class="h-full overflow-auto">
		<PageHeader title="Teams" :subtitle="subtitle">
			<template #controls>
				<Button variant="ghost" icon-left="lucide-chart-gantt" label="Whole schedule" @click="open(null)" />
				<Button v-if="teams.can_manage" variant="solid" icon-left="lucide-plus" label="New team" @click="create" />
			</template>
		</PageHeader>

		<AsyncState :status="overview.status" :error="overview.error" :empty="!rows.length" @retry="overview.reload">
			<template #loading>
				<SkeletonList :rows="3" />
			</template>
			<template #empty>
				<EmptyState icon="lucide-users-round" title="No teams yet" message="Everything belongs to everyone until you make one. A team is who works together — what their work goes through is the project's business.">
					<Button v-if="teams.can_manage" variant="solid" label="Make the first team" @click="create" />
				</EmptyState>
			</template>

			<div class="mx-auto flex max-w-6xl 2xl:max-w-[88rem] flex-col gap-4 px-4 py-5 sm:px-6">
				<router-link
					v-if="unassigned.tasks || unassigned.projects"
					to="/team/all"
					class="flex items-center gap-3 rounded-6 border border-outline-amber-3 bg-surface-amber-1 px-4 py-3 text-sm text-ink-amber-5 transition-colors hover:border-outline-amber-3 hover:bg-surface-amber-2"
				>
					<Icon icon="lucide-circle-alert" class="size-4 shrink-0" />
					<span class="min-w-0 flex-1">
						{{ unassigned.tasks }} tasks and {{ unassigned.projects }} open projects are on no team yet — they show on every board until you give them one.
					</span>
					<Icon icon="lucide-arrow-right" class="size-4 shrink-0" />
				</router-link>

				<ul class="grid gap-4 md:grid-cols-2 2xl:grid-cols-3">
					<li v-for="row in rows" :key="row.name">
						<article
							:class="[
								'group flex h-full flex-col rounded-7 border bg-surface-base shadow-sm transition-all hover:-translate-y-0.5 hover:shadow-md',
								row.name === teams.current ? 'border-outline-gray-4' : 'border-outline-gray-2',
							]"
						>
							<button
								type="button"
								class="flex flex-1 flex-col gap-3 px-4 pb-3 pt-4 text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
								:aria-label="`Open the ${row.team_name} timeline`"
								@click="open(row.name)"
							>
								<header class="flex items-start gap-3">
									<span :class="['flex size-10 shrink-0 items-center justify-center rounded-6 text-base font-semibold', tone(row).badge]">
										{{ teamInitials(row.team_name) }}
									</span>
									<span class="min-w-0 flex-1">
										<span class="flex items-center gap-1.5">
											<span class="min-w-0 truncate text-lg-semibold text-ink-gray-9">{{ row.team_name }}</span>
											<Chip v-if="row.is_mine" tone="blue" label="Yours" />
										</span>
										<span class="mt-0.5 block truncate text-sm text-ink-gray-5">
											{{ row.description || `${row.stats.people} ${row.stats.people === 1 ? 'person' : 'people'}` }}
										</span>
									</span>
									<Icon icon="lucide-chevron-right" class="mt-2 size-4 shrink-0 text-ink-gray-4 transition-transform group-hover:translate-x-0.5" />
								</header>

								<AvatarStack :people="row.members.filter(Boolean)" :max="6" />

								<dl class="grid grid-cols-4 gap-2 border-t border-outline-gray-1 pt-3">
									<Figure label="In hand" :value="row.stats.open_tasks" />
									<Figure label="Overdue" :value="row.stats.overdue" :tone="row.stats.overdue ? 'red' : 'gray'" />
									<Figure label="Due this week" :value="row.stats.due_this_week" />
									<Figure label="Closed" :value="row.stats.closed_this_week" :tone="row.stats.closed_this_week ? 'green' : 'gray'" />
								</dl>

								<div class="flex flex-col gap-1.5">
									<div class="flex items-baseline justify-between text-sm">
										<span class="text-ink-gray-6">Booked on their work</span>
										<span class="tabular-nums text-ink-gray-7">
											{{ row.stats.booked_hours }}h of {{ row.stats.capacity_hours }}h
										</span>
									</div>
									<span class="flex h-2 overflow-hidden rounded-full bg-surface-gray-3" :aria-label="`${load(row)}% of this week's capacity booked`">
										<span :class="['transition-all', tone(row).bar]" :style="{ width: `${Math.min(100, load(row))}%` }" />
									</span>
									<span class="text-xs text-ink-gray-4">{{ load(row) }}% of the week · {{ row.stats.projects }} open projects</span>
								</div>
							</button>

							<footer class="flex flex-wrap items-center gap-x-2 gap-y-1 border-t border-outline-gray-1 px-4 py-2.5">
								<span :class="['flex items-center gap-1.5 whitespace-nowrap rounded-full px-2 py-0.5 text-sm font-medium', row.streak ? 'bg-surface-amber-1 text-ink-amber-5' : 'text-ink-gray-5']">
									<Icon :icon="row.streak ? 'lucide-flame' : 'lucide-circle-dashed'" class="size-3.5" />
									{{ row.streak ? `${row.streak}-day streak` : 'No streak yet' }}
								</span>
								<span v-if="row.at_risk" class="flex items-center gap-1 whitespace-nowrap text-sm text-ink-red-7">
									<Icon icon="lucide-triangle-alert" class="size-3.5" />
									{{ row.at_risk }} yet to submit today
								</span>
								<span class="ml-auto flex items-center gap-2">
									<span v-if="row.stats.waiting_on_client" class="whitespace-nowrap text-sm text-ink-gray-5">
										{{ row.stats.waiting_on_client }} with clients
									</span>
									<Tooltip v-if="teams.can_manage" text="Edit team">
										<Button variant="ghost" icon="lucide-pencil" :label="`Edit ${row.team_name}`" @click="edit(row)" />
									</Tooltip>
								</span>
							</footer>
						</article>
					</li>

					<li v-if="teams.can_manage">
						<button
							type="button"
							class="flex h-full min-h-48 w-full flex-col items-center justify-center gap-2 rounded-7 border border-dashed border-outline-gray-3 px-4 py-6 text-ink-gray-5 transition-colors hover:border-outline-gray-4 hover:bg-surface-gray-1 hover:text-ink-gray-7 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
							@click="create"
						>
							<Icon icon="lucide-plus" class="size-6" />
							<span class="text-base-medium">New team</span>
							<span class="max-w-56 text-center text-sm">Sales, implementation, delivery — whoever works together.</span>
						</button>
					</li>
				</ul>
			</div>
		</AsyncState>

		<TeamDialog v-model="dialogOpen" :team="editing" @saved="refresh" />
	</div>
</template>

<script setup>
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import { Button, Icon, Tooltip } from 'frappe-ui'
import AsyncState from '@/components/ui/AsyncState.vue'
import AvatarStack from '@/components/ui/AvatarStack.vue'
import Chip from '@/components/ui/Chip.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import Figure from '@/components/ui/Figure.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import SkeletonList from '@/components/ui/SkeletonList.vue'
import TeamDialog from '@/components/team/TeamDialog.vue'
import { useQuery } from '@/composables/useQuery'
import { onChange } from '@/realtime'
import { reloadTeams, setTeam, teamInitials, useTeams } from '@/stores/teams'

const router = useRouter()
const teams = useTeams()
const overview = useQuery('ob_projects.api.teams.get_team_overview')
onChange('task', overview.reload)

const dialogOpen = ref(false)
const editing = ref(null)

const rows = computed(() => overview.data?.teams || [])
const unassigned = computed(() => overview.data?.unassigned || { tasks: 0, projects: 0 })
const subtitle = computed(() => {
	if (!rows.value.length) return 'Who works together'
	const people = new Set(rows.value.flatMap((row) => row.members.map((person) => person.user))).size
	const overdue = rows.value.reduce((sum, row) => sum + row.stats.overdue, 0)
	return `${rows.value.length} teams · ${people} people${overdue ? ` · ${overdue} overdue between them` : ' · nothing overdue'}`
})

function load(row) {
	if (!row.stats.capacity_hours) return 0
	return Math.round((row.stats.booked_hours / row.stats.capacity_hours) * 100)
}

// Colour follows the week's load: quiet, healthy, or more booked than there are hours.
function tone(row) {
	const pct = load(row)
	if (pct > 100) return { bar: 'bg-red-500', badge: 'bg-surface-red-1 text-ink-red-7' }
	if (pct >= 60) return { bar: 'bg-green-500', badge: 'bg-surface-green-1 text-ink-green-5' }
	return { bar: 'bg-blue-500', badge: 'bg-surface-blue-1 text-ink-blue-5' }
}


/** Opening a card is choosing the scope: every board follows the team you picked. */
function open(name) {
	setTeam(name)
	router.push(`/team/${name ? encodeURIComponent(name) : 'all'}`)
}

function create() {
	editing.value = null
	dialogOpen.value = true
}

function edit(row) {
	editing.value = row
	dialogOpen.value = true
}

function refresh() {
	reloadTeams()
	overview.reload()
}
</script>
