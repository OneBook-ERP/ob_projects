<template>
	<div class="mx-auto flex max-w-md flex-col items-center px-4 py-12 text-center" role="alert">
		<div class="mb-3 grid size-10 place-items-center rounded-full bg-surface-red-2 text-ink-red-7">
			<Icon icon="lucide-triangle-alert" class="size-5" />
		</div>
		<h2 class="text-base-semibold text-ink-gray-8">{{ title }}</h2>
		<p class="mt-1 text-base text-ink-gray-5">{{ error?.message || 'Something went wrong. Try again.' }}</p>
		<Button class="mt-4" label="Try again" icon-left="lucide-refresh-cw" @click="$emit('retry')" />
	</div>
</template>

<script setup>
import { Button, Icon } from 'frappe-ui'

defineProps({
	error: { type: Object, default: null },
	title: { type: String, default: "This didn't load" },
})
defineEmits(['retry'])
</script>
