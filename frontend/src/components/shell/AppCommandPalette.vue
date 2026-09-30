<template>
	<Dialog v-model="paletteState.open" :options="{ size: 'xl', position: 'top' }">
		<template #body>
			<div>
				<div class="flex items-center gap-3 border-b border-outline-gray-2 px-4">
					<Icon icon="search" class="size-4 shrink-0 text-ink-gray-5" />
					<input
						id="palette-input"
						ref="inputRef"
						v-model="query"
						type="text"
						role="combobox"
						aria-autocomplete="list"
						aria-expanded="true"
						aria-controls="palette-results"
						:aria-activedescendant="flat.length ? `palette-option-${active}` : undefined"
						autocomplete="off"
						spellcheck="false"
						placeholder="Search tasks, projects and clients, or jump to a page"
						class="w-full border-0 bg-transparent px-0 py-3.5 text-base text-ink-gray-8 placeholder-ink-gray-4 focus:ring-0"
						@keydown.down.prevent="move(1)"
						@keydown.up.prevent="move(-1)"
						@keydown.enter.prevent="choose(flat[active])"
					/>
					<LoadingIndicator v-if="searching" class="size-4 shrink-0 text-ink-gray-5" />
				</div>

				<div id="palette-results" ref="listRef" role="listbox" aria-label="Results" class="max-h-[26rem] overflow-y-auto pb-2">
					<template v-for="group in groups" :key="group.title">
						<p class="px-4 pb-1 pt-3 text-xs font-medium text-ink-gray-5" aria-hidden="true">{{ group.title }}</p>
						<button
							v-for="item in group.items"
							:id="`palette-option-${item.index}`"
							:key="item.key"
							type="button"
							role="option"
							tabindex="-1"
							:aria-selected="item.index === active"
							:class="['mx-2 flex w-[calc(100%-1rem)] min-w-0 items-center gap-3 rounded px-2 py-2 text-left text-base text-ink-gray-8', item.index === active && 'bg-surface-gray-2']"
							@mousemove="active = item.index"
							@click="choose(item)"
						>
							<Icon :icon="item.icon" class="size-4 shrink-0 text-ink-gray-6" />
							<span class="truncate">{{ item.title }}</span>
							<span v-if="item.description" class="ml-auto shrink-0 truncate pl-2 text-sm text-ink-gray-5">{{ item.description }}</span>
						</button>
					</template>
					<p v-if="!flat.length" class="px-4 py-8 text-center text-sm text-ink-gray-5">
						{{ searching ? 'Searching…' : searchError ? `Search failed: ${searchError}` : `Nothing matches “${query.trim()}”.` }}
					</p>
				</div>
			</div>
		</template>
	</Dialog>
</template>

<script setup>
// Own palette rather than frappe-ui's CommandPalette: that one binds v-model on
// headlessui's ComboboxInput, which never emits update:modelValue, so the typed
// query never reached the search.
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { Dialog, LoadingIndicator } from 'frappe-ui'
import Icon from '@/components/Icon.vue'
import { get } from '@/api'
import { openCreateClient, openCreateProject, openCreateTask } from '@/composables/useCreate'
import { paletteState } from '@/composables/usePalette'
import { useTaskDrawer } from '@/composables/useTaskDrawer'

const router = useRouter()
const { openTask } = useTaskDrawer()

const EMPTY = { tasks: [], projects: [], customers: [] }
const ACTIONS = [
	{ key: 'new-task', title: 'New task', icon: 'plus', description: 'C', run: () => openCreateTask() },
	{ key: 'new-project', title: 'New project', icon: 'briefcase', run: () => openCreateProject() },
	{ key: 'new-client', title: 'New client', icon: 'building-2', run: () => openCreateClient() },
]
const PAGES = [
	['Home', '/', 'house'],
	['My Day', '/my-day', 'calendar'],
	['My Tasks', '/my-tasks', 'square-check'],
	['Teams', '/team', 'users-round'],
	['Team schedule', '/team/all', 'chart-gantt'],
	['Clients', '/clients', 'users'],
	['Review queue', '/owner-queue', 'circle-check'],
	['Pipeline', '/pipeline', 'trending-up'],
	['Standup', '/standup', 'activity'],
	['Settings', '/settings', 'settings'],
].map(([title, path, icon]) => ({ key: `page:${path}`, title, icon, run: () => router.push(path) }))

const inputRef = ref(null)
const listRef = ref(null)
const query = ref('')
const results = ref(EMPTY)
const searching = ref(false)
const searchError = ref('')
const active = ref(0)
let timer = null
let latestSearch = 0

watch(query, (value) => {
	clearTimeout(timer)
	searchError.value = ''
	const text = value.trim()
	if (text.length < 2) {
		results.value = EMPTY
		searching.value = false
		return
	}
	searching.value = true
	timer = setTimeout(() => search(text), 200)
})

async function search(text) {
	const requestId = ++latestSearch
	try {
		const data = await get('ob_projects.api.meta.search', { query: text })
		if (requestId === latestSearch) results.value = data
	} catch (error) {
		if (requestId === latestSearch) {
			results.value = EMPTY
			searchError.value = error.message
		}
	} finally {
		if (requestId === latestSearch) searching.value = false
	}
}

const groups = computed(() => {
	const text = query.value.trim().toLowerCase()
	const matches = (item) => !text || item.title.toLowerCase().includes(text)
	const raw = [
		{
			title: 'Tasks',
			items: results.value.tasks.map((task) => ({
				key: `task:${task.name}`,
				title: task.subject,
				description: task.cycle_status,
				icon: 'square-check',
				run: () => openTask(task.name),
			})),
		},
		{
			title: 'Projects',
			items: results.value.projects.map((project) => ({
				key: `project:${project.name}`,
				title: project.project_name,
				description: project.customer,
				icon: 'briefcase',
				run: () => router.push({ path: '/clients', query: { customer: project.customer, project: project.name } }),
			})),
		},
		{
			title: 'Clients',
			items: results.value.customers.map((customer) => ({
				key: `client:${customer.name}`,
				title: customer.customer_name,
				description: customer.short_name,
				icon: 'building-2',
				run: () => router.push({ path: '/clients', query: { customer: customer.name } }),
			})),
		},
		{ title: 'Create', items: ACTIONS.filter(matches) },
		{ title: 'Go to', items: PAGES.filter(matches) },
	].filter((group) => group.items.length)

	let index = 0
	return raw.map((group) => ({ ...group, items: group.items.map((item) => ({ ...item, index: index++ })) }))
})

const flat = computed(() => groups.value.flatMap((group) => group.items))

watch(flat, () => (active.value = 0))

async function move(step) {
	if (!flat.value.length) return
	active.value = (active.value + step + flat.value.length) % flat.value.length
	await nextTick()
	listRef.value?.querySelector(`#palette-option-${active.value}`)?.scrollIntoView({ block: 'nearest' })
}

function choose(item) {
	if (!item) return
	paletteState.open = false
	item.run()
}

watch(
	() => paletteState.open,
	async (open) => {
		if (!open) {
			query.value = ''
			return
		}
		await nextTick()
		inputRef.value?.focus()
	},
)

function onKeydown(event) {
	if (event.key.toLowerCase() === 'k' && (event.metaKey || event.ctrlKey)) {
		event.preventDefault()
		paletteState.open = !paletteState.open
	}
}

onMounted(() => window.addEventListener('keydown', onKeydown))
onBeforeUnmount(() => {
	window.removeEventListener('keydown', onKeydown)
	clearTimeout(timer)
})
</script>
