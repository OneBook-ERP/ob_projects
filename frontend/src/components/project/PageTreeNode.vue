<template>
	<li>
		<div
			:class="[
				'group flex h-8 items-center gap-1 rounded-5 pr-1 text-sm',
				selected === node.name ? 'bg-surface-gray-3 font-medium text-ink-gray-9' : 'text-ink-gray-7 hover:bg-surface-gray-2',
			]"
			:style="{ paddingLeft: `${depth * 14 + 4}px` }"
		>
			<button
				type="button"
				class="flex size-5 shrink-0 items-center justify-center rounded-4 text-ink-gray-5 hover:text-ink-gray-8"
				:class="{ invisible: !node.children.length }"
				:aria-label="open ? `Collapse ${node.title}` : `Expand ${node.title}`"
				:aria-expanded="open"
				@click="open = !open"
			>
				<Icon :icon="open ? 'lucide-chevron-down' : 'lucide-chevron-right'" class="size-3.5" />
			</button>
			<button type="button" class="min-w-0 flex-1 truncate py-1 text-left" @click="emit('select', node.name)">{{ node.title }}</button>
			<Dropdown :options="menu">
				<button
					type="button"
					class="flex size-6 shrink-0 items-center justify-center rounded-4 text-ink-gray-5 opacity-0 hover:bg-surface-gray-3 hover:text-ink-gray-8 focus-visible:opacity-100 group-hover:opacity-100"
					:aria-label="`Actions for ${node.title}`"
				>
					<Icon icon="lucide-ellipsis" class="size-4" />
				</button>
			</Dropdown>
		</div>
		<ul v-if="open && node.children.length">
			<PageTreeNode
				v-for="(child, index) in node.children"
				:key="child.name"
				:node="child"
				:siblings="node.children"
				:index="index"
				:depth="depth + 1"
				:selected="selected"
				@select="emit('select', $event)"
				@action="(action, page) => emit('action', action, page)"
			/>
		</ul>
	</li>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { Dropdown, Icon } from 'frappe-ui'

const props = defineProps({
	node: { type: Object, required: true },
	siblings: { type: Array, required: true },
	index: { type: Number, required: true },
	depth: { type: Number, default: 0 },
	selected: { type: String, default: null },
})
const emit = defineEmits(['select', 'action'])

const open = ref(props.depth === 0)
// Opening a page deep in the tree opens the way down to it.
watch(
	() => props.selected,
	(name) => {
		if (name && contains(props.node, name) && name !== props.node.name) open.value = true
	},
	{ immediate: true },
)

const menu = computed(() => [
	{ label: 'New sub-page', icon: 'lucide-file-plus', onClick: () => emit('action', 'add', props.node) },
	{ label: 'Rename', icon: 'lucide-pencil', onClick: () => emit('action', 'rename', props.node) },
	...(props.index > 0 ? [{ label: 'Move up', icon: 'lucide-arrow-up', onClick: () => emit('action', 'up', props.node) }] : []),
	...(props.index < props.siblings.length - 1 ? [{ label: 'Move down', icon: 'lucide-arrow-down', onClick: () => emit('action', 'down', props.node) }] : []),
	{ label: 'Move to…', icon: 'lucide-folder-input', onClick: () => emit('action', 'move', props.node) },
	{ label: 'Delete', icon: 'lucide-trash-2', onClick: () => emit('action', 'delete', props.node) },
])

function contains(node, name) {
	return node.name === name || node.children.some((child) => contains(child, name))
}
</script>
