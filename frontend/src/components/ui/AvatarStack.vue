<template>
	<Tooltip :text="people.map((person) => person.full_name).join(', ')" :disabled="!people.length">
		<span class="flex items-center -space-x-1.5" :aria-label="people.map((person) => person.full_name).join(', ')">
			<span v-for="person in people.slice(0, max)" :key="person.user" class="rounded-full ring-2 ring-surface-white">
				<Avatar :image="person.user_image || undefined" :label="person.full_name" :size="size" />
			</span>
			<span
				v-if="people.length > max"
				class="z-10 grid size-5 place-items-center rounded-full bg-surface-gray-3 text-[10px] font-semibold text-ink-gray-7 ring-2 ring-surface-white"
			>
				+{{ people.length - max }}
			</span>
		</span>
	</Tooltip>
</template>

<script setup>
import { Avatar, Tooltip } from 'frappe-ui'

defineProps({
	people: { type: Array, default: () => [] },
	max: { type: Number, default: 3 },
	size: { type: String, default: 'sm' },
})
</script>
