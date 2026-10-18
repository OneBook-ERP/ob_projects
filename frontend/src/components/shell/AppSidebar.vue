<template>
	<Sidebar :collapsible="false" width="14rem" class="border-x border-outline-gray-1">
		<!-- The team scope filters every board, so it lives on the header of every section. -->
		<SidebarHeader :title="section.label" :subtitle="scopeLabel" :show-logo="false" :menu-items="scopeMenu" />

		<div class="flex min-h-0 flex-1 flex-col gap-3 overflow-y-auto pb-4 pt-1">
			<template v-for="group in groups" :key="group.label || 'main'">
				<SidebarSection v-if="group.label" :label="group.label" collapsible>
					<SidebarItem v-for="item in group.items" :key="item.label" v-bind="itemProps(item)" />
				</SidebarSection>
				<div v-else class="flex flex-col gap-0.5">
					<SidebarItem v-for="item in group.items" :key="item.label" v-bind="itemProps(item)" />
				</div>
			</template>

			<SidebarSection v-if="mine.length" label="Pinned" collapsible>
				<PinItem v-for="view in mine" :key="view.name" :view="view" @edit="editPin" />
			</SidebarSection>
			<SidebarSection v-if="shared.length" label="Shared pins" collapsible>
				<PinItem v-for="view in shared" :key="view.name" :view="view" @edit="editPin" />
			</SidebarSection>
		</div>
	</Sidebar>

	<SavedViewDialog v-if="editingPin" v-model:open="pinDialogOpen" :view="editingPin" :route="editingPin.route" :state="editingPin.state" />
</template>

<script setup>
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Sidebar, SidebarHeader, SidebarItem, SidebarSection } from 'frappe-ui'
import PinItem from '@/components/shell/PinItem.vue'
import SavedViewDialog from '@/components/shell/SavedViewDialog.vue'
import { SECTIONS, isRouteActive } from '@/design/navigation'
import { setTeam, useTeams } from '@/stores/teams'
import { useSavedViews } from '@/stores/views'

const route = useRoute()
const router = useRouter()
const teams = useTeams()
const views = useSavedViews()

const section = computed(() => SECTIONS.find((row) => row.key === route.meta.section) || SECTIONS[0])

const scheduleItems = computed(() => [
	{ label: 'Everyone', icon: 'lucide-chart-gantt', route: '/team/all' },
	...teams.teams.map((team) => ({ label: team.team_name, icon: 'lucide-users-round', route: `/team/${encodeURIComponent(team.name)}` })),
])

const groups = computed(() =>
	section.value.groups
		.map((group) => (group.key === 'schedules' ? { ...group, items: scheduleItems.value } : group))
		.filter((group) => group.items.length),
)

// A pinned view is a page plus `?view=`, so the page's own row steps back while a pin is open.
function itemProps(item) {
	return { label: item.label, icon: item.icon, route: item.route, active: !route.query.view && isRouteActive(route, item.route) }
}

const scopeLabel = computed(() => teams.teams.find((team) => team.name === teams.current)?.team_name || 'Every team')

const scopeMenu = computed(() => [
	{
		group: 'Show work for',
		options: [
			{ label: 'Every team', icon: 'lucide-layers', selected: !teams.current, onClick: () => setTeam(null) },
			...teams.teams.map((team) => ({
				label: team.team_name,
				icon: 'lucide-users-round',
				selected: teams.current === team.name,
				onClick: () => setTeam(team.name),
			})),
		],
	},
])

// Pins sit in the section that owns the page they open.
const sectionPins = computed(() => views.views.filter((view) => router.resolve(view.route).meta.section === section.value.key))
const mine = computed(() => sectionPins.value.filter((view) => !view.is_public))
const shared = computed(() => sectionPins.value.filter((view) => view.is_public))

const pinDialogOpen = ref(false)
const editingPin = ref(null)

function editPin(view) {
	editingPin.value = view
	pinDialogOpen.value = true
}
</script>
