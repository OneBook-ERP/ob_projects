<template>
	<div class="mx-auto flex max-w-sm flex-col items-center px-4 py-12 text-center">
		<div class="mb-3 grid size-10 place-items-center rounded-full bg-surface-gray-2 text-ink-gray-5">
			<Icon :icon="icon" class="size-5" />
		</div>
		<h2 class="text-base font-semibold text-ink-gray-8">{{ title }}</h2>
		<p v-if="message" class="mt-1 text-base text-ink-gray-5">{{ message }}</p>
		<div v-if="$slots.default" class="mt-4 flex flex-wrap justify-center gap-2">
			<slot />
		</div>
	</div>
</template>

<script setup>
import Icon from '@/components/Icon.vue'

defineProps({
	icon: { type: String, default: 'inbox' },
	title: { type: String, required: true },
	message: { type: String, default: '' },
})
</script>
