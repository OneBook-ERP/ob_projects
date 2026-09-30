<template>
	<div class="flex h-full min-h-0 flex-col">
		<PageHeader :title="customer ? customerName : 'Clients'" :subtitle="subtitle">
			<template #controls>
				<TeamScopeChip />
				<div class="w-56 2xl:w-72">
					<Picker :model-value="customer" :options="customerOptions()" placeholder="Pick a client" @update:model-value="selectCustomer" />
				</div>
				<BoardControls v-if="customer" :prefs="prefs" />
			</template>
			<template #actions>
				<Button v-if="customer" icon-left="user-plus" label="Client access" @click="accessOpen = true" />
				<Dropdown :options="createOptions">
					<Button variant="solid" icon-left="plus" label="New" icon-right="chevron-down" />
				</Dropdown>
			</template>
			<template v-if="customer" #toolbar>
				<FilterBar :filters="prefs.filters" :fields="['project', 'assignee']" :customer="customer" pin-route="/clients" :pin-state="currentState" />
			</template>
		</PageHeader>

		<div v-if="!customer" class="min-h-0 flex-1 overflow-auto px-4 py-6 sm:px-6">
			<EmptyState
				v-if="meta.loaded && !meta.customers.length"
				icon="building-2"
				title="No clients yet"
				message="Add your first client, then create a project for them."
			>
				<Button variant="solid" label="Add a client" @click="openCreateClient" />
			</EmptyState>
			<ul v-else class="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
				<li v-for="row in clientRows" :key="row.name">
					<button
						type="button"
						class="flex w-full flex-col gap-1 rounded-lg border border-outline-gray-2 p-4 text-left transition-colors hover:border-outline-gray-3 hover:bg-surface-gray-1 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
						@click="selectCustomer(row.name)"
					>
						<span class="flex items-center gap-2">
							<span class="truncate font-medium text-ink-gray-9">{{ row.customer_name }}</span>
							<Chip v-if="row.short_name" :label="row.short_name" />
						</span>
						<span class="text-sm text-ink-gray-5">
							{{ row.projects.length ? row.projects.map((p) => p.project_name).join(', ') : 'No projects yet' }}
						</span>
					</button>
				</li>
			</ul>
		</div>

		<AsyncState v-else :status="board.status" :error="board.error" :empty="!tasks.length" @retry="board.reload">
			<template #loading>
				<SkeletonBoard />
			</template>
			<template #empty>
				<EmptyState
					v-if="hasFilters"
					icon="square-check"
					title="No tasks match these filters"
					message="Try widening the search or clearing a filter."
				>
					<Button label="Clear filters" @click="Object.assign(prefs.filters, EMPTY_FILTERS)" />
				</EmptyState>
				<EmptyState
					v-else-if="!clientProjects.length"
					icon="briefcase"
					:title="`${customerName} has no projects yet`"
					message="Tasks belong to a project. Create one to start planning work."
				>
					<Button variant="solid" label="Create a project" @click="openCreateProject({ customer })" />
				</EmptyState>
				<KanbanBoard v-else :tasks="[]" editable :quick-add-defaults="{ customer }" @refresh="board.reload" />
			</template>
			<KanbanBoard
				v-if="prefs.view === 'board'"
				:tasks="tasks"
				:group-by="prefs.groupBy"
				editable
				show-project
				:quick-add-defaults="{ customer }"
				@patch="board.patchTask"
				@refresh="board.reload"
			/>
			<div v-else class="min-h-0 flex-1 overflow-auto">
				<TaskListView :tasks="tasks" show-project />
			</div>
		</AsyncState>

		<ClientAccessDialog v-if="customer" v-model:open="accessOpen" :customer="customer" :customer-name="customerName" />
	</div>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Button, Dropdown } from 'frappe-ui'
import BoardControls from '@/components/board/BoardControls.vue'
import FilterBar from '@/components/board/FilterBar.vue'
import KanbanBoard from '@/components/board/KanbanBoard.vue'
import TaskListView from '@/components/board/TaskListView.vue'
import ClientAccessDialog from '@/components/create/ClientAccessDialog.vue'
import { EMPTY_FILTERS } from '@/components/board/filters'
import AsyncState from '@/components/ui/AsyncState.vue'
import Chip from '@/components/ui/Chip.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import Picker from '@/components/ui/Picker.vue'
import SkeletonBoard from '@/components/ui/SkeletonBoard.vue'
import { openCreateClient, openCreateProject, openCreateTask } from '@/composables/useCreate'
import { useSavedView } from '@/composables/useSavedView'
import { useTaskBoard } from '@/composables/useTaskBoard'
import { useViewPrefs } from '@/composables/useViewPrefs'
import { isDone } from '@/design/status'
import { customerOptions, useMeta } from '@/stores/meta'
import TeamScopeChip from '@/components/shell/TeamScopeChip.vue'
import { useTeams } from '@/stores/teams'

const route = useRoute()
const router = useRouter()
const meta = useMeta()
const teams = useTeams()
const prefs = useViewPrefs('clients', { view: 'board', groupBy: 'status', filters: EMPTY_FILTERS })

const customer = computed(() => route.query.customer || null)
const accessOpen = ref(false)
// A pin on this page remembers which client it was showing.
const { currentState } = useSavedView(prefs, { query: () => ({ customer: customer.value || undefined }) })

// Deep links from Pipeline and search land here with ?project=…; apply it as a filter.
watch(
	() => route.query.project,
	(project) => {
		if (project) prefs.filters.project = project
	},
	{ immediate: true },
)

const board = useTaskBoard(
	'ob_projects.api.boards.get_client_board',
	() => ({ customer: customer.value, filters: prefs.filters, team: teams.current }),
	{ enabled: () => Boolean(customer.value) },
)

const tasks = computed(() => board.data || [])
const hasFilters = computed(() => Object.values(prefs.filters).some(Boolean))
const customerName = computed(() => meta.customers.find((row) => row.name === customer.value)?.customer_name || customer.value)
const clientProjects = computed(() => meta.projects.filter((project) => project.customer === customer.value))

const clientRows = computed(() =>
	meta.customers.map((row) => ({ ...row, projects: meta.projects.filter((project) => project.customer === row.name) })),
)

const subtitle = computed(() => {
	if (!customer.value) return meta.loaded ? `${meta.customers.length} clients` : ''
	if (!board.loaded) return ''
	const open = tasks.value.filter((task) => !isDone(task.cycle_status)).length
	return `${clientProjects.value.length} projects · ${open} open tasks`
})

const createOptions = computed(() => [
	...(customer.value
		? [
				{ label: 'Task', icon: 'lucide-square-check', onClick: () => openCreateTask({ customer: customer.value }) },
				{ label: 'Project', icon: 'briefcase', onClick: () => openCreateProject({ customer: customer.value }) },
			]
		: [{ label: 'Project', icon: 'briefcase', onClick: () => openCreateProject() }]),
	{ label: 'Client', icon: 'lucide-building-2', onClick: openCreateClient },
])

function selectCustomer(name) {
	prefs.filters.project = null
	router.push({ query: name ? { customer: name } : {} })
}
</script>
