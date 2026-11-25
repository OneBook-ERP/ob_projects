<template>
	<div class="flex items-center gap-3 rounded-5 border border-outline-gray-2 bg-surface-gray-1 p-2.5">
		<router-link to="/owner-queue" class="flex min-w-0 flex-1 items-center gap-2 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3">
			<Icon icon="lucide-circle-check" class="size-4 shrink-0 text-ink-gray-6" />
			<span class="min-w-0">
				<span class="block text-base-medium text-ink-gray-9">{{ count }} {{ count === 1 ? 'review' : 'reviews' }} waiting</span>
				<span class="block text-sm text-ink-gray-5">Worked from the Review queue →</span>
			</span>
		</router-link>
		<slot />
	</div>
</template>

<script setup>
import { Icon } from 'frappe-ui'

defineProps({
	count: { type: Number, required: true },
})
</script>
