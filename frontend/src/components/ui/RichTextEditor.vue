<template>
	<div class="flex flex-col gap-1">
		<span v-if="label" class="text-xs text-ink-gray-5">{{ label }}</span>
		<Editor
			:model-value="modelValue"
			:extensions="EXTENSIONS"
			:placeholder="placeholder"
			:autofocus="autofocus"
			:upload-function="uploadTo ? uploadImage : undefined"
			@change="(value) => $emit('update:modelValue', value)"
		>
			<div class="overflow-hidden rounded-5 border border-outline-gray-2 bg-surface-base focus-within:border-outline-gray-4">
				<EditorFixedMenu :items="uploadTo ? [...TOOLBAR, Separator, InsertImage] : TOOLBAR" size="sm" class="border-b border-outline-gray-1 px-1.5 py-1" />
				<EditorContent :class="['prose-sm px-3 py-2 focus:outline-none', compact ? 'min-h-[4.5rem]' : tall ? 'min-h-[24rem]' : 'min-h-[8rem]']" />
			</div>
		</Editor>
		<span v-if="hint" class="text-xs text-ink-gray-4">Markdown works: type <code>1.</code> or <code>-</code> for lists, <code>**bold**</code>, or paste formatted text.</span>
	</div>
</template>

<script setup>
// The editor turns typed Markdown shortcuts into formatting and converts pasted
// Markdown on paste. Images are off unless `uploadTo` is given: an image pasted
// with nowhere to live would be lost. `{}` uploads it unattached, for a form
// whose document does not exist yet; the server attaches it once it does.
import {
	Blockquote,
	Bold,
	BulletList,
	Editor,
	EditorContent,
	EditorFixedMenu,
	H2,
	H3,
	InlineCode,
	InsertImage,
	InsertLink,
	Italic,
	OrderedList,
	Paragraph,
	RichTextKit,
	Separator,
	Strike,
} from 'frappe-ui/editor'
import { upload } from 'frappe-ui'

const props = defineProps({
	modelValue: { type: String, default: '' },
	placeholder: { type: String, default: '' },
	label: { type: String, default: '' },
	autofocus: { type: Boolean, default: false },
	compact: { type: Boolean, default: false },
	tall: { type: Boolean, default: false },
	hint: { type: Boolean, default: true },
	// { doctype, docname }: where pasted and inserted images are attached; {} for not yet.
	uploadTo: { type: Object, default: null },
})
defineEmits(['update:modelValue'])

// Read once: the editor is built with its extensions and does not rebuild.
const EXTENSIONS = [
	RichTextKit.configure({
		heading: { levels: [2, 3] },
		...(props.uploadTo ? {} : { image: false }),
		video: false,
		attachment: false,
		table: false,
		iframe: false,
		slashCommands: false,
		mention: false,
		tag: false,
	}),
]

const TOOLBAR = [Paragraph, H2, H3, Separator, Bold, Italic, Strike, InsertLink, Separator, BulletList, OrderedList, Separator, Blockquote, InlineCode]

function uploadImage(file) {
	const { doctype, docname } = props.uploadTo
	return upload(file, { private: true, ...(doctype && docname ? { doctype, docname } : {}) })
}
</script>
