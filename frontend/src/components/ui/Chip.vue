<template>
	<span
		:class="[
			'inline-flex max-w-full items-center gap-1 whitespace-nowrap rounded px-1.5 py-0.5 text-xs font-medium',
			TONE_CLASSES[tone] || TONE_CLASSES.gray,
		]"
	>
		<Icon v-if="icon" :icon="icon" class="size-3" />
		<span class="truncate"><slot>{{ label }}</slot></span>
	</span>
</template>

<script setup>
import Icon from '@/components/Icon.vue'
import { TONE_CLASSES } from '@/design/tones'

defineProps({
	label: { type: [String, Number], default: '' },
	tone: { type: String, default: 'gray' },
	icon: { type: String, default: null },
})
</script>
