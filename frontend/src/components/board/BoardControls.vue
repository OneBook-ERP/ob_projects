<template>
	<TabButtons v-model="prefs.view" :options="viewButtons" />
	<Dropdown v-if="prefs.view === 'board'" :options="groupOptions">
		<Button :label="`Group: ${groupLabel}`" icon-right="lucide-chevron-down" />
	</Dropdown>
</template>

<script setup>
import { computed } from 'vue'
import { Button, Dropdown, TabButtons } from 'frappe-ui'
import { GROUP_BY_OPTIONS } from '@/design/grouping'

const props = defineProps({
	// Reactive view prefs: { view: 'board' | 'list', groupBy }
	prefs: { type: Object, required: true },
	views: { type: Array, default: () => ['board', 'list'] },
})

const VIEW_LABELS = { board: 'Board', list: 'List', calendar: 'Timeline' }

const viewButtons = computed(() => props.views.map((value) => ({ label: VIEW_LABELS[value], value })))
const groupLabel = computed(() => GROUP_BY_OPTIONS.find((option) => option.value === props.prefs.groupBy)?.label)
const groupOptions = computed(() =>
	GROUP_BY_OPTIONS.map((option) => ({
		label: option.label,
		icon: option.value === props.prefs.groupBy ? 'lucide-check' : undefined,
		onClick: () => (props.prefs.groupBy = option.value),
	})),
)
</script>
