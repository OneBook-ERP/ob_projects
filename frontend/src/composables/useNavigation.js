import { computed } from 'vue'
import { SECTIONS } from '@/design/navigation'
import { session } from '@/stores/session'
import { useTeams } from '@/stores/teams'

/** The sections this person can open, with the per-team schedules filled in. */
export function useNavSections() {
	const teams = useTeams()
	const scheduleItems = computed(() => [
		{ label: 'Everyone', icon: 'lucide-chart-gantt', route: '/team/all' },
		...teams.teams.map((team) => ({ label: team.team_name, icon: 'lucide-users-round', route: `/team/${encodeURIComponent(team.name)}` })),
	])
	return computed(() =>
		SECTIONS.filter((section) => !section.managerOnly || session.is_system_manager).map((section) => ({
			...section,
			groups: section.groups
				.map((group) => (group.key === 'schedules' ? { ...group, items: scheduleItems.value } : group))
				.map((group) => ({ ...group, items: group.items.filter((item) => !item.can || session[item.can]) }))
				.filter((group) => group.items.length),
		})),
	)
}
