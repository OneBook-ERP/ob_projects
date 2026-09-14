<template>
	<Autocomplete multiple :options="userOptions()" :model-value="selectedOptions" :placeholder="placeholder" :label="label" @update:model-value="select">
		<template v-if="compact" #target="{ togglePopover }">
			<button
				type="button"
				:aria-label="people.length ? `Assigned to ${people.map((p) => p.full_name).join(', ')}. Change assignees` : 'Assign this task'"
				:class="[
					'flex items-center gap-1 rounded-full focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-4',
					!people.length && 'border border-dashed border-outline-gray-3 px-2 py-0.5 text-xs text-ink-gray-5 hover:border-outline-gray-4 hover:text-ink-gray-7',
				]"
				:disabled="disabled"
				@click="togglePopover()"
			>
				<AvatarStack v-if="people.length" :people="people" size="sm" />
				<template v-else>
					<Icon icon="user-plus" class="size-3.5" />
					Assign
				</template>
			</button>
		</template>
	</Autocomplete>
</template>

<script setup>
import { computed } from 'vue'
import { Autocomplete } from 'frappe-ui'
import Icon from '@/components/Icon.vue'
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

// Autocomplete resolves plain values against the options it is currently showing,
// which are filtered while someone types — so already-selected people vanished and
// the next pick was lost. Handing it whole options avoids that lookup.
const selectedOptions = computed(() =>
	people.value.map((person) => ({ label: person.full_name, value: person.user, image: person.user_image })),
)

function select(options) {
	emit('update:modelValue', (options || []).map((option) => (option && typeof option === 'object' ? option.value : option)))
}
</script>
