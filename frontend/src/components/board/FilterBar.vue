<template>
	<div class="flex flex-wrap items-center gap-2">
		<div class="w-full sm:w-56 2xl:w-72">
			<TextInput v-model="filters.search" :debounce="300" placeholder="Search tasks" aria-label="Search tasks" />
		</div>
		<div v-if="fields.includes('project')" class="w-40">
			<Picker v-model="filters.project" :options="projectOptions(customer)" placeholder="Any project" />
		</div>
		<div v-if="fields.includes('assignee')" class="w-40">
			<Picker v-model="filters.assignee" :options="userOptions()" placeholder="Anyone" />
		</div>
		<div class="w-36 2xl:w-48">
			<Picker v-model="filters.task_type" :options="meta.task_types" placeholder="Any type" />
		</div>
		<div class="w-40 2xl:w-48">
			<Picker v-model="filters.ob_work_nature" :options="natureOptions()" placeholder="Any nature" />
		</div>
		<div class="w-40 2xl:w-48">
			<Picker v-model="filters.ob_module" :options="moduleOptions()" placeholder="Any module" />
		</div>
		<div class="w-32 2xl:w-48">
			<Picker v-model="filters.priority" :options="meta.priorities" placeholder="Any priority" />
		</div>
		<div class="w-32 2xl:w-48">
			<Picker v-model="filters.task_size" :options="sizeOptions()" placeholder="Any size" />
		</div>
		<div class="w-36 2xl:w-48">
			<Picker v-model="filters.due" :options="DUE_OPTIONS" placeholder="Any due date" />
		</div>
		<ToggleChip v-model="filters.bounced" label="Sent back" icon="lucide-rotate-ccw" />
		<ToggleChip v-model="filters.needs_clarification" label="Needs clarification" icon="lucide-circle-alert" />
		<ToggleChip v-model="filters.hide_done" label="Hide done" icon="lucide-circle-check" />
		<Button v-if="activeCount" variant="ghost" icon-left="lucide-x" :label="`Clear ${activeCount}`" @click="clear" />
		<Button v-if="pinRoute" class="ml-auto" icon-left="lucide-bookmark" label="Pin this view" @click="pinOpen = true" />
		<SavedViewDialog v-if="pinRoute" v-model:open="pinOpen" :route="pinRoute" :state="pinState?.() || { filters: { ...filters } }" />
	</div>
</template>

<script setup>
import { computed, ref } from 'vue'
import { Button, TextInput } from 'frappe-ui'
import SavedViewDialog from '@/components/shell/SavedViewDialog.vue'
import Picker from '@/components/ui/Picker.vue'
import ToggleChip from '@/components/ui/ToggleChip.vue'
import { moduleOptions, natureOptions, projectOptions, sizeOptions, useMeta, userOptions } from '@/stores/meta'
import { EMPTY_FILTERS } from './filters'

const DUE_OPTIONS = [
	{ label: 'Overdue', value: 'overdue' },
	{ label: 'Due today', value: 'today' },
	{ label: 'Due in 7 days', value: 'week' },
	{ label: 'No due date', value: 'none' },
]

const props = defineProps({
	// A reactive object shaped like EMPTY_FILTERS; the bar edits it in place.
	filters: { type: Object, required: true },
	fields: { type: Array, default: () => ['project', 'assignee'] },
	customer: { type: String, default: null },
	// Set both to offer "Pin this view": where the pin opens, and what it remembers.
	pinRoute: { type: String, default: null },
	pinState: { type: Function, default: null },
})

const meta = useMeta()
const pinOpen = ref(false)

const activeCount = computed(() => Object.keys(EMPTY_FILTERS).filter((key) => props.filters[key]).length)

function clear() {
	Object.assign(props.filters, EMPTY_FILTERS)
}
</script>
