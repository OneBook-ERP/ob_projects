import { reactive } from 'vue'
import { get } from '../api'

// Picker options shared by every create dialog and filter bar, loaded once.
export const meta = reactive({
	loaded: false,
	error: null,
	users: [],
	projects: [],
	customers: [],
	task_types: [],
	task_sizes: [],
	modules: [],
	work_natures: [],
	priorities: [],
	delivery_stages: [],
	cycle_statuses: [],
})

let pending = null

export function useMeta() {
	if (!meta.loaded && !pending) reloadMeta()
	return meta
}

export function reloadMeta() {
	pending = get('ob_projects.api.meta.get_board_meta')
		.then((result) => Object.assign(meta, result, { loaded: true, error: null }))
		.catch((error) => {
			meta.error = error
		})
		.finally(() => {
			pending = null
		})
	return pending
}

export function userOptions() {
	return meta.users.map((person) => ({ label: person.full_name, value: person.user, image: person.user_image }))
}

export function projectOptions(customer = null) {
	return meta.projects
		.filter((project) => !customer || project.customer === customer)
		.map((project) => ({ label: project.project_name, value: project.name, description: project.customer }))
}

export function customerOptions() {
	return meta.customers.map((customer) => ({
		label: customer.customer_name,
		value: customer.name,
		description: customer.short_name || undefined,
	}))
}

export function moduleOptions() {
	return meta.modules.map((module) => ({ label: module.module_name, value: module.name, description: module.description || undefined }))
}

export function natureOptions() {
	return meta.work_natures.map((row) => ({ label: row.nature, value: row.name, description: row.description || undefined }))
}

export function sizeOptions() {
	return meta.task_sizes.map((size) => ({ label: `${size.size} · ${size.estimate}`, value: size.name }))
}

export function sizeLabel(name) {
	const size = meta.task_sizes.find((row) => row.name === name)
	return size ? `${size.size} · ${size.estimate}` : name
}
