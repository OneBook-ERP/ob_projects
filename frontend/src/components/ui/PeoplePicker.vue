<template>
	<MultiSelect class="w-full" :options="userOptions()" :model-value="modelValue" :placeholder="placeholder" :label="label" :disabled="disabled" @update:model-value="(users) => emit('update:modelValue', users)">
		<template v-if="compact" #trigger>
			<button
				type="button"
				:aria-label="people.length ? `Assigned to ${people.map((p) => p.full_name).join(', ')}. Change assignees` : 'Assign this task'"
				:class="[
					'flex items-center gap-1 rounded-full focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-4',
					!people.length && 'border border-dashed border-outline-gray-3 px-2 py-0.5 text-xs text-ink-gray-5 hover:border-outline-gray-4 hover:text-ink-gray-7',
				]"
				:disabled="disabled"
			>
				<AvatarStack v-if="people.length" :people="people" size="sm" />
				<template v-else>
					<Icon icon="lucide-user-plus" class="size-3.5" />
					Assign
				</template>
			</button>
		</template>
		<template v-if="!compact && people.length" #prefix>
			<AvatarStack :people="people" size="xs" />
		</template>
		<template v-if="!compact && people.length" #summary>
			<span class="truncate">{{ people.map((person) => person.full_name).join(', ') }}</span>
		</template>
	</MultiSelect>
</template>

<script setup>
import { computed } from 'vue'
import { Icon, MultiSelect } from 'frappe-ui'
import AvatarStack from './AvatarStack.vue'
import { meta, useMeta, userOptions } from '@/stores/meta'

const props = defineProps({
	modelValue: { type: Array, default: () => [] },
	placeholder: { type: String, default: 'Unassigned' },
	label: { type: String, default: undefined },
	// A small avatar button instead of a full field, for cards.
	compact: { type: Boolean, default: false },
	disabled: { type: Boolean, default: false },
})
const emit = defineEmits(['update:modelValue'])

useMeta()

const people = computed(() =>
	props.modelValue.map((user) => meta.users.find((person) => person.user === user) || { user, full_name: user }),
)
</script>
