<template>
	<div class="flex flex-col gap-2 px-4 py-4 sm:px-6" aria-busy="true" aria-label="Loading">
		<div v-for="row in rows" :key="row" class="flex animate-pulse items-center gap-3 rounded-5 border border-outline-gray-1 p-3">
			<div class="size-2 rounded-full bg-surface-gray-3" />
			<div class="h-3 rounded-4 bg-surface-gray-3" :style="{ width: `${40 + ((row * 17) % 45)}%` }" />
			<div class="ml-auto h-3 w-16 rounded-4 bg-surface-gray-2" />
		</div>
	</div>
</template>

<script setup>
defineProps({ rows: { type: Number, default: 5 } })
</script>
