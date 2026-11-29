<template>
	<div class="flex min-h-0 flex-1 flex-col md:flex-row">
		<aside class="flex shrink-0 flex-col border-b border-outline-gray-2 md:w-64 md:border-b-0 md:border-r">
			<header class="flex items-center justify-between px-3 py-2.5">
				<h3 class="text-sm-medium text-ink-gray-6">Pages</h3>
				<Button variant="ghost" icon="lucide-plus" aria-label="New page" title="New page" @click="add(null)" />
			</header>
			<ErrorState v-if="pages.status === 'error'" :error="pages.error" @retry="pages.reload" />
			<SkeletonList v-else-if="pages.status === 'loading'" :rows="4" />
			<p v-else-if="!tree.length" class="px-4 pb-4 text-sm text-ink-gray-5">No pages yet.</p>
			<ul v-else class="max-h-60 overflow-auto px-1.5 pb-3 md:max-h-none md:flex-1">
				<PageTreeNode
					v-for="(node, index) in tree"
					:key="node.name"
					:node="node"
					:siblings="tree"
					:index="index"
					:selected="selected"
					@select="select"
					@action="onAction"
				/>
			</ul>
		</aside>

		<section class="min-h-0 min-w-0 flex-1 overflow-auto">
			<EmptyState
				v-if="pages.status === 'ready' && !tree.length"
				icon="lucide-book-open"
				title="Start the project's knowledge"
				message="Setup notes, decisions, client contacts, how-tos. Pages can hold pages, like folders."
			>
				<Button variant="solid" icon-left="lucide-plus" label="New page" @click="add(null)" />
			</EmptyState>
			<EmptyState v-else-if="pages.status === 'ready' && !selected" icon="lucide-book-open" title="Pick a page" message="Choose a page on the left, or start a new one." />
			<ErrorState v-else-if="page.status === 'error'" :error="page.error" @retry="page.reload" />
			<SkeletonList v-else-if="selected && !page.data" :rows="5" />
			<article v-else-if="page.data" class="mx-auto flex max-w-4xl flex-col gap-4 p-4 sm:p-6">
				<nav v-if="trail.length" class="flex flex-wrap items-center gap-1 text-sm text-ink-gray-5" aria-label="Where this page sits">
					<template v-for="crumb in trail" :key="crumb.name">
						<button type="button" class="hover:text-ink-gray-8 hover:underline" @click="select(crumb.name)">{{ crumb.title }}</button>
						<Icon icon="lucide-chevron-right" class="size-3.5" />
					</template>
				</nav>

				<template v-if="editing">
					<TextInput v-model="draft.title" placeholder="Page title" aria-label="Page title" class="text-xl" />
					<RichTextEditor
						:key="page.data.name"
						v-model="draft.content"
						:upload-to="{ doctype: 'OB Project Page', docname: page.data.name }"
						placeholder="Write it down: steps, decisions, who to call. Paste images straight in."
						tall
						autofocus
					/>
					<div class="flex justify-end gap-2">
						<Button label="Cancel" :disabled="saving" @click="editing = false" />
						<Button variant="solid" label="Save" :loading="saving" :disabled="!draft.title.trim()" @click="save" />
					</div>
				</template>
				<template v-else>
					<header class="flex items-start gap-3">
						<div class="min-w-0 flex-1">
							<h2 class="text-2xl font-semibold text-ink-gray-9">{{ page.data.title }}</h2>
							<p class="mt-1 text-sm text-ink-gray-5">
								<template v-if="page.data.last_edited">Last edited by {{ page.data.last_edited.full_name }} · </template>{{ timeAgo(page.data.modified) }}
							</p>
						</div>
						<Button icon-left="lucide-pencil" label="Edit" @click="startEditing" />
					</header>
					<div v-if="page.data.content" class="prose prose-sm max-w-none text-ink-gray-8" v-html="page.data.content" />
					<button
						v-else
						type="button"
						class="rounded-6 border border-dashed border-outline-gray-3 px-4 py-10 text-center text-base text-ink-gray-5 hover:bg-surface-gray-1"
						@click="startEditing"
					>
						This page is empty. Click to write.
					</button>
				</template>

				<section class="flex flex-col gap-2 border-t border-outline-gray-2 pt-4" aria-labelledby="page-files">
					<div class="flex items-center justify-between">
						<h3 id="page-files" class="text-sm-medium text-ink-gray-6">Attachments</h3>
						<FileUploader doctype="OB Project Page" :docname="page.data.name" private @success="onUploaded" @failure="onUploadFailed">
							<template #default="{ openFileSelector, uploading, progress }">
								<Button icon-left="lucide-paperclip" :label="uploading ? `Uploading… ${progress}%` : 'Attach'" :disabled="uploading" @click="openFileSelector" />
							</template>
						</FileUploader>
					</div>
					<ul v-if="page.data.files.length" class="divide-y divide-outline-gray-1">
						<li v-for="file in page.data.files" :key="file.name" class="flex items-center gap-3 py-2">
							<Icon :icon="fileIcon(file.file_name)" class="size-4 shrink-0 text-ink-gray-5" />
							<a :href="file.file_url" target="_blank" rel="noopener" class="min-w-0 flex-1 truncate text-sm text-ink-gray-8 hover:underline">{{ file.file_name }}</a>
							<span class="shrink-0 text-xs tabular-nums text-ink-gray-5">{{ formatSize(file.file_size) }} · {{ timeAgo(file.creation) }}</span>
						</li>
					</ul>
					<p v-else class="text-sm text-ink-gray-5">No files on this page.</p>
				</section>
			</article>
		</section>

		<Dialog v-model="naming.open" :title="naming.page ? 'Rename page' : naming.parent ? `New page under ${naming.parent.title}` : 'New page'" size="md">
			<form class="flex flex-col gap-4" @submit.prevent>
				<FormControl v-model="naming.title" label="Title" placeholder="Server access" autofocus @keydown.enter.prevent="saveName" />
			</form>
			<template #actions>
				<div class="flex justify-end gap-2">
					<Button label="Cancel" @click="naming.open = false" />
					<Button variant="solid" :label="naming.page ? 'Rename' : 'Create'" :loading="busy" :disabled="!naming.title.trim()" @click="saveName" />
				</div>
			</template>
		</Dialog>

		<Dialog v-model="moving.open" :title="`Move ${moving.page?.title || ''}`" size="md">
			<Picker v-model="moving.parent" label="Put it under" :options="moveOptions" placeholder="The top of the tree" />
			<template #actions>
				<div class="flex justify-end gap-2">
					<Button label="Cancel" @click="moving.open = false" />
					<Button variant="solid" label="Move" :loading="busy" @click="move(moving.page, moving.parent === TOP ? null : moving.parent)" />
				</div>
			</template>
		</Dialog>

		<Dialog v-model="removing.open" title="Delete page" size="md">
			<p class="text-base text-ink-gray-7">
				Delete <strong>{{ removing.page?.title }}</strong>? Its text and any files attached to it are deleted too. This can't be undone.
			</p>
			<template #actions>
				<div class="flex justify-end gap-2">
					<Button label="Cancel" @click="removing.open = false" />
					<Button variant="solid" theme="red" label="Delete" :loading="busy" @click="remove" />
				</div>
			</template>
		</Dialog>
	</div>
</template>

<script setup>
import { computed, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Button, Dialog, FileUploader, FormControl, Icon, TextInput } from 'frappe-ui'
import PageTreeNode from '@/components/project/PageTreeNode.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import ErrorState from '@/components/ui/ErrorState.vue'
import Picker from '@/components/ui/Picker.vue'
import RichTextEditor from '@/components/ui/RichTextEditor.vue'
import SkeletonList from '@/components/ui/SkeletonList.vue'
import { call } from '@/api'
import { useQuery } from '@/composables/useQuery'
import { timeAgo } from '@/design/dates'
import { fileIcon, formatSize } from '@/design/files'
import { showToast } from '@/utils/toast'

const TOP = '__top'

const props = defineProps({ project: { type: String, required: true } })

const route = useRoute()
const router = useRouter()
const pages = useQuery('ob_projects.api.project_pages.get_pages', () => ({ project: props.project }))
// The open page lives in the URL, so a page can be linked to.
const selected = computed(() => route.query.page || null)
const page = useQuery('ob_projects.api.project_pages.get_page', () => ({ name: selected.value }), { enabled: () => Boolean(selected.value) })

const editing = ref(false)
const saving = ref(false)
const busy = ref(false)
const draft = reactive({ title: '', content: '' })
const naming = reactive({ open: false, page: null, parent: null, title: '' })
const moving = reactive({ open: false, page: null, parent: TOP })
const removing = reactive({ open: false, page: null })

const byName = computed(() => Object.fromEntries((pages.data || []).map((row) => [row.name, row])))
const tree = computed(() => {
	const nodes = Object.fromEntries((pages.data || []).map((row) => [row.name, { ...row, children: [] }]))
	const roots = []
	for (const row of pages.data || []) {
		const parent = row.parent_page && nodes[row.parent_page]
		;(parent ? parent.children : roots).push(nodes[row.name])
	}
	return roots
})
const trail = computed(() => {
	const crumbs = []
	let parent = byName.value[selected.value]?.parent_page
	while (parent && byName.value[parent]) {
		crumbs.unshift(byName.value[parent])
		parent = byName.value[parent].parent_page
	}
	return crumbs
})
const moveOptions = computed(() => {
	const blocked = descendants(moving.page?.name)
	return [
		{ label: 'The top of the tree', value: TOP },
		...(pages.data || []).filter((row) => !blocked.has(row.name)).map((row) => ({ label: pathOf(row.name), value: row.name })),
	]
})

// Leaving a page drops an unsaved edit of it, the way closing a dialog would.
watch(selected, () => (editing.value = false))
// A page that is gone (deleted, or a stale link) falls back to the first one.
watch(
	() => [pages.status, selected.value],
	() => {
		if (pages.status !== 'ready') return
		if (!selected.value || !byName.value[selected.value]) {
			const first = tree.value[0]?.name
			if (first !== selected.value) select(first || null)
		}
	},
	{ immediate: true },
)

function select(name) {
	return router.replace({ query: { ...route.query, page: name || undefined } })
}

function startEditing() {
	draft.title = page.data.title
	draft.content = page.data.content
	editing.value = true
}

async function save() {
	saving.value = true
	try {
		const saved = await call('ob_projects.api.project_pages.save_page', {
			project: props.project,
			name: page.data.name,
			title: draft.title,
			content: draft.content,
		})
		page.setData(saved)
		editing.value = false
		pages.reload()
	} catch (error) {
		toastError("Couldn't save the page", error)
	} finally {
		saving.value = false
	}
}

function add(parent) {
	Object.assign(naming, { open: true, page: null, parent, title: '' })
}

async function saveName() {
	if (!naming.title.trim()) return
	busy.value = true
	try {
		const saved = await call('ob_projects.api.project_pages.save_page', {
			project: props.project,
			name: naming.page?.name,
			parent_page: naming.parent?.name,
			title: naming.title,
		})
		naming.open = false
		await pages.reload()
		if (naming.page) {
			if (selected.value === saved.name) page.setData(saved)
		} else {
			// After the URL has moved: changing page closes the editor.
			await select(saved.name)
			page.setData(saved)
			startEditing()
		}
	} catch (error) {
		toastError("Couldn't save the page", error)
	} finally {
		busy.value = false
	}
}

function onAction(action, node) {
	if (action === 'add') return add(node)
	if (action === 'rename') return Object.assign(naming, { open: true, page: node, parent: null, title: node.title })
	if (action === 'move') return Object.assign(moving, { open: true, page: node, parent: node.parent_page || TOP })
	if (action === 'delete') return Object.assign(removing, { open: true, page: node })
	const siblings = (pages.data || []).filter((row) => (row.parent_page || null) === (node.parent_page || null))
	const at = siblings.findIndex((row) => row.name === node.name)
	// "Before" is read from the list without the page in it, hence +2 going down.
	const before = action === 'up' ? siblings[at - 1]?.name : siblings[at + 2]?.name
	move(node, node.parent_page || null, before)
}

async function move(node, parent, before = null) {
	busy.value = true
	try {
		pages.setData(await call('ob_projects.api.project_pages.move_page', { name: node.name, parent_page: parent, before }))
		moving.open = false
	} catch (error) {
		toastError("Couldn't move the page", error)
	} finally {
		busy.value = false
	}
}

async function remove() {
	busy.value = true
	try {
		pages.setData(await call('ob_projects.api.project_pages.delete_page', { name: removing.page.name }))
		removing.open = false
	} catch (error) {
		toastError("Couldn't delete the page", error)
	} finally {
		busy.value = false
	}
}

function onUploaded(file) {
	showToast({ title: 'Attached', text: file?.file_name, icon: 'lucide-check' })
	page.reload()
}

function onUploadFailed(error) {
	toastError("Couldn't upload the file", error)
}

function descendants(name) {
	const blocked = new Set(name ? [name] : [])
	let grew = true
	while (grew) {
		grew = false
		for (const row of pages.data || []) {
			if (row.parent_page && blocked.has(row.parent_page) && !blocked.has(row.name)) {
				blocked.add(row.name)
				grew = true
			}
		}
	}
	return blocked
}

function pathOf(name) {
	const parts = []
	let row = byName.value[name]
	while (row) {
		parts.unshift(row.title)
		row = byName.value[row.parent_page]
	}
	return parts.join(' › ')
}

function toastError(title, error) {
	showToast({ title, text: error?.message || String(error || ''), icon: 'lucide-x', iconClasses: 'text-ink-red-7' })
}
</script>
