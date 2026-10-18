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
				<Button v-if="customer" icon-left="lucide-user-plus" label="Client access" @click="accessOpen = true" />
				<Dropdown :options="createOptions">
					<Button variant="solid" icon-left="lucide-plus" label="New" icon-right="lucide-chevron-down" />
				</Dropdown>
			</template>
			<template v-if="!customer && clientRows.length" #toolbar>
				<TabButtons v-model="listPrefs.status" :options="clientTabs" />
				<TextInput v-model="clientSearch" type="search" placeholder="Search clients" class="ml-auto w-56">
					<template #prefix><Icon icon="lucide-search" class="size-4 text-ink-gray-5" /></template>
				</TextInput>
			</template>
			<template v-else-if="customer" #toolbar>
				<FilterBar :filters="prefs.filters" :fields="['project', 'assignee']" :customer="customer" pin-route="/clients" :pin-state="currentState" />
			</template>
		</PageHeader>

		<AsyncState v-if="!customer" :status="clients.status" :error="clients.error" :empty="!clientRows.length" @retry="clients.reload">
			<template #loading>
				<SkeletonList />
			</template>
			<template #empty>
				<EmptyState icon="lucide-building-2" title="No clients yet" message="Add your first client, then create a project for them.">
					<Button variant="solid" label="Add a client" @click="openCreateClient" />
				</EmptyState>
			</template>
			<div class="min-h-0 flex-1 overflow-auto px-4 py-4 sm:px-6">
				<ul class="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
					<li v-for="row in visibleClients" :key="row.name">
						<ClientCard :client="row" @click="selectCustomer(row.name)" />
					</li>
				</ul>
				<p v-if="!visibleClients.length" class="py-10 text-center text-sm text-ink-gray-5">No clients match.</p>
			</div>
		</AsyncState>

		<AsyncState v-else :status="board.status" :error="board.error" :empty="!tasks.length" @retry="board.reload">
			<template #loading>
				<SkeletonBoard />
			</template>
			<template #empty>
				<EmptyState
					v-if="hasFilters"
					icon="lucide-square-check"
					title="No tasks match these filters"
					message="Try widening the search or clearing a filter."
				>
					<Button label="Clear filters" @click="Object.assign(prefs.filters, EMPTY_FILTERS)" />
				</EmptyState>
				<EmptyState
					v-else-if="!clientProjects.length"
					icon="lucide-briefcase"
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
import { Button, Dropdown, Icon, TabButtons, TextInput } from 'frappe-ui'
import ClientCard from '@/components/clients/ClientCard.vue'
import BoardControls from '@/components/board/BoardControls.vue'
import FilterBar from '@/components/board/FilterBar.vue'
import KanbanBoard from '@/components/board/KanbanBoard.vue'
import TaskListView from '@/components/board/TaskListView.vue'
import ClientAccessDialog from '@/components/create/ClientAccessDialog.vue'
import { EMPTY_FILTERS } from '@/components/board/filters'
import AsyncState from '@/components/ui/AsyncState.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import Picker from '@/components/ui/Picker.vue'
import SkeletonBoard from '@/components/ui/SkeletonBoard.vue'
import SkeletonList from '@/components/ui/SkeletonList.vue'
import { openCreateClient, openCreateProject, openCreateTask } from '@/composables/useCreate'
import { useSavedView } from '@/composables/useSavedView'
import { useTaskBoard } from '@/composables/useTaskBoard'
import { useViewPrefs } from '@/composables/useViewPrefs'
import { CLIENT_STATUS, statusTabs } from '@/design/projectStatus'
import { isDone } from '@/design/status'
import { useQuery } from '@/composables/useQuery'
import { onChange } from '@/realtime'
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

// The project filter is shared by every client's board, so another client's project would empty this one.
watch(
	[customer, () => meta.projects],
	() => {
		const project = meta.projects.find((row) => row.name === prefs.filters.project)
		if (project && project.customer !== customer.value) prefs.filters.project = null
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

const listPrefs = useViewPrefs('clients-list', { status: 'all' })
const clientSearch = ref('')
const clients = useQuery('ob_projects.api.projects.get_clients', () => ({ team: teams.current }), {
	enabled: () => !customer.value,
})
onChange('project', () => clients.reload())

const clientRows = computed(() => clients.data || [])
const clientTabs = computed(() => statusTabs(clientRows.value, 'status', CLIENT_STATUS))
// A remembered tab can empty out (the last client in UAT goes live); fall back to all.
watch(clientTabs, (options) => {
	if (clients.loaded && !options.some((option) => option.value === listPrefs.status)) listPrefs.status = 'all'
})
const visibleClients = computed(() => {
	const needle = clientSearch.value.trim().toLowerCase()
	return clientRows.value.filter(
		(row) =>
			(listPrefs.status === 'all' || row.status === listPrefs.status) &&
			(!needle || `${row.customer_name} ${row.short_name || ''}`.toLowerCase().includes(needle)),
	)
})

const subtitle = computed(() => {
	if (!customer.value) {
		if (!clients.loaded) return ''
		const active = clientRows.value.filter((row) => ['onboarding', 'in_delivery', 'in_uat'].includes(row.status)).length
		return `${clientRows.value.length} clients · ${active} active`
	}
	if (!board.loaded) return ''
	const open = tasks.value.filter((task) => !isDone(task.cycle_status)).length
	return `${clientProjects.value.length} projects · ${open} open tasks`
})

const createOptions = computed(() => [
	...(customer.value
		? [
				{ label: 'Task', icon: 'lucide-square-check', onClick: () => openCreateTask({ customer: customer.value }) },
				{ label: 'Project', icon: 'lucide-briefcase', onClick: () => openCreateProject({ customer: customer.value }) },
			]
		: [{ label: 'Project', icon: 'lucide-briefcase', onClick: () => openCreateProject() }]),
	{ label: 'Client', icon: 'lucide-building-2', onClick: openCreateClient },
])

function selectCustomer(name) {
	prefs.filters.project = null
	router.push({ query: name ? { customer: name } : {} })
}
</script>
