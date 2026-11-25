<template>
	<div class="grid gap-5 lg:grid-cols-[minmax(0,1fr)_22rem]">
		<section class="flex flex-col gap-3" aria-labelledby="week-committed">
			<header class="flex flex-wrap items-baseline justify-between gap-2">
				<h2 id="week-committed" class="text-base-semibold text-ink-gray-8">Committed this week</h2>
				<span :class="['text-sm tabular-nums', overbooked ? 'text-ink-red-7' : 'text-ink-gray-5']">
					{{ plannedHours }}h of {{ week.capacity_hours }}h
				</span>
			</header>
			<span class="flex h-2 overflow-hidden rounded-full bg-surface-gray-3" :aria-label="`${load}% of the week's capacity planned`">
				<span :class="overbooked ? 'bg-red-500' : load >= 60 ? 'bg-green-500' : 'bg-amber-500'" :style="{ width: `${Math.min(100, load)}%` }" />
			</span>

			<EmptyState v-if="!draft.length" icon="lucide-calendar-range" title="Nothing committed yet" message="Add the tasks this week is for from the list beside." />
			<ul v-else class="divide-y divide-outline-gray-1 rounded-6 border border-outline-gray-2">
				<li v-for="(item, index) in draft" :key="item.name" class="flex items-center gap-3 px-3 py-2">
					<button type="button" class="min-w-0 flex-1 text-left" @click="openTask(item.name)">
						<span class="block truncate text-base-medium text-ink-gray-9">{{ item.subject }}</span>
						<span class="flex items-center gap-2 text-sm text-ink-gray-5">
							<StatusDot :status="item.cycle_status" />
							<span class="truncate">{{ item.project_name }}</span>
							<Chip v-if="item.carried_over" tone="amber" label="Carried over" />
						</span>
					</button>
					<div class="w-20">
						<FormControl v-model="item.planned_hours" type="number" min="0" step="0.5" :aria-label="`Hours for ${item.subject}`" @update:model-value="dirty = true" />
					</div>
					<span class="text-sm text-ink-gray-5">h</span>
					<Button variant="ghost" icon="lucide-x" :label="`Remove ${item.subject}`" @click="remove(index)" />
				</li>
			</ul>

			<FormControl v-model="note" type="textarea" label="Plan note (optional)" :rows="2" placeholder="What this week is about" @update:model-value="dirty = true" />
			<div class="flex items-center gap-2">
				<Button variant="solid" label="Save plan" :loading="saving" :disabled="!dirty" @click="save" />
				<span v-if="week.plan?.planned_by" class="text-sm text-ink-gray-5">Last planned by {{ plannerName }}</span>
			</div>
		</section>

		<section class="flex flex-col gap-3" aria-labelledby="week-open">
			<h2 id="week-open" class="text-base-semibold text-ink-gray-8">
				Open tasks <span class="text-sm font-normal tabular-nums text-ink-gray-5">{{ available.length }}</span>
			</h2>
			<p v-if="!available.length" class="rounded-5 border border-dashed border-outline-gray-2 px-3 py-4 text-center text-sm text-ink-gray-4">
				Every open task is in the plan.
			</p>
			<ul v-else class="flex flex-col gap-2">
				<li v-for="card in available" :key="card.name" class="flex items-center gap-2 rounded-5 border border-outline-gray-2 p-2.5">
					<button type="button" class="min-w-0 flex-1 text-left" @click="openTask(card.name)">
						<span class="block truncate text-base-medium text-ink-gray-9">{{ card.subject }}</span>
						<span class="flex items-center gap-1.5 text-sm text-ink-gray-5">
							<span class="truncate">{{ card.project_name }}</span>
							<Chip v-if="dueInfo(card.exp_end_date)" :tone="dueInfo(card.exp_end_date).tone" :label="dueInfo(card.exp_end_date).label" />
						</span>
					</button>
					<Button icon-left="lucide-plus" :label="`${card.suggested_hours}h`" :title="`Commit ${card.subject} for ${card.suggested_hours}h`" @click="add(card)" />
				</li>
			</ul>
		</section>
	</div>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { Button, FormControl } from 'frappe-ui'
import Chip from '@/components/ui/Chip.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import StatusDot from '@/components/ui/StatusDot.vue'
import { useTaskDrawer } from '@/composables/useTaskDrawer'
import { dueInfo } from '@/design/dates'
import { meta, useMeta } from '@/stores/meta'

const props = defineProps({
	week: { type: Object, required: true },
	saving: { type: Boolean, default: false },
})
const emit = defineEmits(['save'])

const { openTask } = useTaskDrawer()
useMeta()
const draft = ref([])
const note = ref('')
const dirty = ref(false)

// Reset the draft whenever a different week or person loads, or a save returns.
watch(
	() => props.week,
	(week) => {
		draft.value = week.items.map((item) => ({ ...item }))
		note.value = week.plan?.note || ''
		dirty.value = false
	},
	{ immediate: true },
)

const inDraft = computed(() => new Set(draft.value.map((item) => item.name)))
const available = computed(() => [
	...props.week.candidates.filter((card) => !inDraft.value.has(card.name)),
	// Removed from the draft but not saved yet: offer it back.
	...props.week.items.filter((item) => !inDraft.value.has(item.name)).map((item) => ({ ...item, suggested_hours: item.planned_hours })),
])
const plannedHours = computed(() => Math.round(draft.value.reduce((sum, item) => sum + Number(item.planned_hours || 0), 0) * 10) / 10)
const load = computed(() => (props.week.capacity_hours ? Math.round((plannedHours.value / props.week.capacity_hours) * 100) : 0))
const overbooked = computed(() => plannedHours.value > props.week.capacity_hours)
const plannerName = computed(() => meta.users.find((person) => person.user === props.week.plan.planned_by)?.full_name || props.week.plan.planned_by)

function add(card) {
	draft.value.push({ ...card, planned_hours: card.suggested_hours })
	dirty.value = true
}

function remove(index) {
	draft.value.splice(index, 1)
	dirty.value = true
}

function save() {
	emit('save', {
		items: draft.value.map((item) => ({ task: item.name, planned_hours: Number(item.planned_hours || 0) })),
		note: note.value,
	})
}
</script>
