import { reactive } from 'vue'

// App-wide create dialogs, mounted once in the internal layout and opened from
// anywhere: a page header, a column's context, the command palette, or `c`.
export const createState = reactive({
	task: { open: false, defaults: {} },
	project: { open: false, defaults: {} },
	client: { open: false },
})

export function openCreateTask(defaults = {}) {
	Object.assign(createState.task, { open: true, defaults })
}

export function openCreateProject(defaults = {}) {
	Object.assign(createState.project, { open: true, defaults })
}

export function openCreateClient() {
	createState.client.open = true
}
