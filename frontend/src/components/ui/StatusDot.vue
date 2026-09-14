<template>
	<span class="inline-flex min-w-0 items-center gap-1.5 text-xs text-ink-gray-6">
		<span :class="['size-2 shrink-0 rounded-full', statusMeta(status).dot]" aria-hidden="true" />
		<span class="truncate">{{ statusLabel(status, { forClient }) }}</span>
	</span>
</template>

<script setup>
import { statusLabel, statusMeta } from '@/design/status'

defineProps({
	status: { type: String, default: '' },
	forClient: { type: Boolean, default: false },
})
</script>
