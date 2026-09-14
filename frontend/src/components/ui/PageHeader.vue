<template>
	<header class="border-b border-outline-gray-2 bg-surface-white px-4 py-3 sm:px-6">
		<div class="flex flex-wrap items-center gap-x-4 gap-y-2">
			<div class="min-w-0 flex-1">
				<h1 class="truncate text-lg font-semibold text-ink-gray-9">{{ title }}</h1>
				<p v-if="subtitle" class="truncate text-sm tabular-nums text-ink-gray-5">{{ subtitle }}</p>
			</div>
			<div v-if="$slots.controls" class="flex flex-wrap items-center gap-2">
				<slot name="controls" />
			</div>
			<div v-if="$slots.actions" class="flex items-center gap-2">
				<slot name="actions" />
			</div>
		</div>
		<div v-if="$slots.toolbar" class="mt-3 flex flex-wrap items-center gap-2">
			<slot name="toolbar" />
		</div>
	</header>
</template>

<script setup>
defineProps({
	title: { type: String, required: true },
	subtitle: { type: String, default: '' },
})
</script>
