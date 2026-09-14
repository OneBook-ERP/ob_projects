<template>
	<section class="flex flex-col gap-5 p-6">
		<header>
			<h2 class="text-base font-semibold text-ink-gray-9">{{ title }}</h2>
			<p v-if="description" class="mt-1 text-sm text-ink-gray-5">{{ description }}</p>
		</header>
		<p v-if="readOnly" class="flex items-center gap-2 rounded-md bg-surface-gray-2 px-3 py-2 text-sm text-ink-gray-6" role="status">
			<Icon icon="eye" class="size-4" />
			You can view these. Projects Managers and System Managers can change them.
		</p>
		<slot />
		<footer v-if="!readOnly && $slots.actions" class="flex items-center justify-end gap-2 border-t border-outline-gray-2 pt-4">
			<slot name="actions" />
		</footer>
	</section>
</template>

<script setup>
import Icon from '@/components/Icon.vue'

defineProps({
	title: { type: String, required: true },
	description: { type: String, default: '' },
	readOnly: { type: Boolean, default: false },
})
</script>
