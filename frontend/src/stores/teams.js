import { computed, reactive, watch } from 'vue'
import { call, get } from '../api'

// Which team's work you are looking at. Nothing chosen means all of it, which is
// what a site with one team sees and what keeps team-less work visible.
const STORAGE_KEY = 'ob-projects-team'

export const teams = reactive({
	loaded: false,
	can_manage: false,
	sees_every_team: false,
	mine: [],
	teams: [],
	current: read(),
})

let pending = null

export function useTeams() {
	if (!teams.loaded && !pending) reloadTeams()
	return teams
}

export function reloadTeams() {
	pending = get('ob_projects.api.teams.get_teams')
		.then((result) => {
			Object.assign(teams, result, { loaded: true })
			// A team that has gone, or one you were taken off, stops being your scope.
			if (teams.current && !teams.teams.some((team) => team.name === teams.current)) setTeam(null)
		})
		.catch(() => null)
		.finally(() => {
			pending = null
		})
	return pending
}

export async function saveTeam(team) {
	Object.assign(teams, await call('ob_projects.api.teams.save_team', team), { loaded: true })
	return teams
}

export async function deleteTeam(name) {
	Object.assign(teams, await call('ob_projects.api.teams.delete_team', { name }), { loaded: true })
	return teams
}

export function setTeam(name) {
	teams.current = name || null
}

export function teamOptions() {
	return teams.teams.map((team) => ({ label: team.team_name, value: team.name }))
}

export function teamInitials(name) {
	return (name || '?')
		.split(/\s+/)
		.slice(0, 2)
		.map((word) => word[0]?.toUpperCase() || '')
		.join('')
}

/** The team to send with a query, as a plain value pages can spread into params. */
export const currentTeam = computed(() => teams.current || null)

function read() {
	try {
		return localStorage.getItem(STORAGE_KEY) || null
	} catch {
		return null
	}
}

watch(
	() => teams.current,
	(value) => {
		try {
			if (value) localStorage.setItem(STORAGE_KEY, value)
			else localStorage.removeItem(STORAGE_KEY)
		} catch {
			// Not remembered; it still applies for this visit.
		}
	},
)
