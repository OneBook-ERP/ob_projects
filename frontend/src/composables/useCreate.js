import { reactive } from 'vue'

// App-wide create dialogs, mounted once in the internal layout and opened from
// anywhere: a page header, a column's context, the command palette, or `c`.
export const createState = reactive({
	task: { open: false, defaults: {}, onCreated: null },
	project: { open: false, defaults: {} },
	client: { open: false },
})

// `onCreated(card)` lets the opener take the new task in, e.g. a week plan's goal;
// without it the new task opens in the drawer.
export function openCreateTask(defaults = {}, { onCreated = null } = {}) {
	Object.assign(createState.task, { open: true, defaults, onCreated })
}

export function openCreateProject(defaults = {}) {
	Object.assign(createState.project, { open: true, defaults })
}

export function openCreateClient() {
	createState.client.open = true
}
