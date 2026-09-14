<template>
	<Tooltip :text="person?.full_name || ''" :disabled="!person">
		<Avatar :image="person?.user_image || undefined" :label="person?.full_name || '?'" :size="size" />
	</Tooltip>
</template>

<script setup>
import { Avatar, Tooltip } from 'frappe-ui'

defineProps({
	person: { type: Object, default: null },
	size: { type: String, default: 'sm' },
})
</script>
