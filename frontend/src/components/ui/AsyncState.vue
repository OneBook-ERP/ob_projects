<template>
	<slot v-if="status === 'loading' || status === 'idle'" name="loading">
		<SkeletonList />
	</slot>
	<ErrorState v-else-if="status === 'error'" :error="error" @retry="$emit('retry')" />
	<template v-else>
		<div
			v-if="error"
			class="mx-4 mt-3 flex flex-wrap items-center gap-2 rounded-md bg-surface-amber-2 px-3 py-2 text-sm text-ink-amber-3 sm:mx-6"
			role="status"
		>
			<Icon icon="triangle-alert" class="size-4" />
			<span class="flex-1">Couldn't refresh — showing the last loaded data. {{ error.message }}</span>
			<Button size="sm" label="Retry" @click="$emit('retry')" />
		</div>
		<slot v-if="empty" name="empty" />
		<slot v-else />
	</template>
</template>

<script setup>
import { Button } from 'frappe-ui'
import Icon from '@/components/Icon.vue'
import ErrorState from './ErrorState.vue'
import SkeletonList from './SkeletonList.vue'

defineProps({
	status: { type: String, required: true },
	error: { type: Object, default: null },
	empty: { type: Boolean, default: false },
})
defineEmits(['retry'])
</script>
