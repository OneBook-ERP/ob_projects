<template>
	<Tooltip :text="people.map((person) => person.full_name).join(', ')" :disabled="!people.length">
		<span class="flex items-center -space-x-1.5" :aria-label="people.map((person) => person.full_name).join(', ')">
			<span v-for="person in people.slice(0, max)" :key="person.user" :class="['flex rounded-full', RING]">
				<Avatar :image="person.user_image || undefined" :label="person.full_name" :size="size" />
			</span>
			<span
				v-if="people.length > max"
				:class="['z-10 grid shrink-0 place-items-center rounded-full bg-surface-gray-3 text-2xs font-semibold text-ink-gray-7', RING, OVERFLOW_SIZE[size] || 'size-6']"
			>
				+{{ people.length - max }}
			</span>
		</span>
	</Tooltip>
</template>

<script setup>
import { Avatar, Tooltip } from 'frappe-ui'

// The preset only defines ring colours under `outline`, so the card colour is read from its variable.
const RING = 'ring-2 ring-[color:var(--surface-base)]'
const OVERFLOW_SIZE = { xs: 'size-4', sm: 'size-5', md: 'size-6', lg: 'size-7', xl: 'size-8' }

defineProps({
	people: { type: Array, default: () => [] },
	max: { type: Number, default: 3 },
	size: { type: String, default: 'sm' },
})
</script>
