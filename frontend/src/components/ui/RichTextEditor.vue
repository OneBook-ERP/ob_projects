<template>
	<div class="flex flex-col gap-1">
		<span v-if="label" class="text-xs text-ink-gray-5">{{ label }}</span>
		<div class="rich-text overflow-hidden rounded-md border border-outline-gray-2 bg-surface-white focus-within:border-outline-gray-4">
			<TextEditor
				:content="modelValue"
				:placeholder="placeholder"
				:fixed-menu="TOOLBAR"
				:bubble-menu="false"
				:autofocus="autofocus"
				:editor-class="['prose prose-sm max-w-none px-3 py-2 focus:outline-none', compact ? 'min-h-[4.5rem]' : 'min-h-[8rem]']"
				@change="(value) => $emit('update:modelValue', value)"
			/>
		</div>
		<span v-if="hint" class="text-[11px] text-ink-gray-4">Markdown works: type <code>1.</code> or <code>-</code> for lists, <code>**bold**</code>, or paste formatted text.</span>
	</div>
</template>

<script setup>
// frappe-ui's editor already turns typed Markdown shortcuts into formatting and
// converts pasted Markdown (e.g. from an LLM) on paste; this adds a toolbar
// and one consistent look for descriptions and comments.
import { TextEditor } from 'frappe-ui'

const TOOLBAR = [
	'Paragraph',
	['Heading 2', 'Heading 3'],
	'Separator',
	'Bold',
	'Italic',
	'Strikethrough',
	'Link',
	'Separator',
	'Bullet List',
	'Numbered List',
	'Task List',
	'Separator',
	'Blockquote',
	'Code',
]

defineProps({
	modelValue: { type: String, default: '' },
	placeholder: { type: String, default: '' },
	label: { type: String, default: '' },
	autofocus: { type: Boolean, default: false },
	compact: { type: Boolean, default: false },
	hint: { type: Boolean, default: true },
})
defineEmits(['update:modelValue'])
</script>

<style>
/* The fixed toolbar sits flush with the field instead of floating above it. */
.rich-text > div > div:first-child:not(.ProseMirror) {
	border-bottom: 1px solid var(--outline-gray-1, rgba(0, 0, 0, 0.06));
	padding: 0.25rem 0.375rem;
}
</style>
