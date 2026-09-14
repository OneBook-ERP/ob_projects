<template>
	<div :class="['flex w-full min-w-0 items-center gap-3 rounded px-2 py-2 text-base text-ink-gray-8', active && 'bg-surface-gray-2']">
		<Icon v-if="item.icon" :icon="item.icon" class="size-4 shrink-0 text-ink-gray-6" />
		<span class="truncate">{{ item.title }}</span>
		<span v-if="item.description" class="ml-auto shrink-0 truncate pl-2 text-sm text-ink-gray-5">{{ item.description }}</span>
	</div>
</template>

<script setup>
import Icon from '@/components/Icon.vue'

defineProps({
	item: { type: Object, required: true },
	active: { type: Boolean, default: false },
})
</script>
