<template>
	<div class="grid gap-5 lg:grid-cols-[minmax(0,1fr)_22rem]">
		<section class="flex flex-col gap-3" aria-labelledby="week-committed">
			<header class="flex flex-wrap items-baseline justify-between gap-2">
				<h2 id="week-committed" class="text-base-semibold text-ink-gray-8">This week's plan</h2>
				<span :class="['text-sm tabular-nums', overbooked ? 'text-ink-red-7' : 'text-ink-gray-5']">
					{{ plannedHours }}h of {{ week.capacity_hours }}h
				</span>
			</header>
			<span class="flex h-2 overflow-hidden rounded-full bg-surface-gray-3" :aria-label="`${load}% of the week's capacity planned`">
				<span :class="overbooked ? 'bg-red-500' : load >= 60 ? 'bg-green-500' : 'bg-amber-500'" :style="{ width: `${Math.min(100, load)}%` }" />
			</span>

			<GoalCard
				v-for="(goal, index) in goals"
				:key="goal.key"
				:goal="goal"
				:tasks="items.filter((item) => item.goal === goal.key)"
				:candidates="available"
				@change="dirty = true"
				@remove="removeGoal(index)"
				@add-task="(name) => addTask(name, goal.key)"
				@remove-task="removeTask"
				@new-task="newTask(goal)"
				@make-task="newTask(goal, goal.title)"
			/>
			<Button class="self-start" icon-left="lucide-target" label="Add a goal" @click="addGoal" />

			<section v-if="loose.length" class="flex flex-col gap-2" aria-labelledby="week-loose">
				<h3 id="week-loose" class="text-sm-medium text-ink-gray-6">Other tasks</h3>
				<ul class="divide-y divide-outline-gray-1 rounded-6 border border-outline-gray-2">
					<PlanTaskRow v-for="item in loose" :key="item.name" :item="item" @change="dirty = true" @remove="removeTask(item)" />
				</ul>
			</section>
			<EmptyState
				v-if="!goals.length && !loose.length"
				icon="lucide-calendar-range"
				title="Nothing planned yet"
				message="Add a goal for what this week should close — with tasks under it, or none — or add tasks from the list beside."
			/>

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
					<Dropdown :options="addOptions(card)">
						<Button icon-left="lucide-plus" :label="`${card.suggested_hours}h`" :title="`Plan ${card.subject}`" />
					</Dropdown>
				</li>
			</ul>
		</section>
	</div>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { Button, Dropdown, FormControl } from 'frappe-ui'
import Chip from '@/components/ui/Chip.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import GoalCard from '@/components/week/GoalCard.vue'
import PlanTaskRow from '@/components/week/PlanTaskRow.vue'
import { openCreateTask } from '@/composables/useCreate'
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
const goals = ref([])
const items = ref([])
const note = ref('')
const dirty = ref(false)
// Tasks made from this screen before it is saved, so they can be planned at once.
const created = ref([])

// Reset the draft whenever a different week or person loads, or a save returns.
watch(
	() => props.week,
	(week) => {
		goals.value = (week.goals || []).map((goal) => ({ ...goal }))
		items.value = week.items.map((item) => ({ ...item }))
		note.value = week.plan?.note || ''
		dirty.value = false
		created.value = []
	},
	{ immediate: true },
)

const inPlan = computed(() => new Set(items.value.map((item) => item.name)))
const loose = computed(() => items.value.filter((item) => !item.goal))
const pool = computed(() => [
	...props.week.candidates,
	// Taken out of the plan but not saved yet: offer it back.
	...props.week.items.map((item) => ({ ...item, suggested_hours: item.planned_hours })),
	...created.value,
])
const available = computed(() => {
	const seen = new Set()
	return pool.value.filter((card) => !inPlan.value.has(card.name) && !seen.has(card.name) && seen.add(card.name))
})
const plannedHours = computed(() => {
	const goalHours = goals.value.filter((goal) => !items.value.some((item) => item.goal === goal.key))
	const total = [...goalHours, ...items.value].reduce((sum, row) => sum + Number(row.planned_hours || 0), 0)
	return Math.round(total * 10) / 10
})
const load = computed(() => (props.week.capacity_hours ? Math.round((plannedHours.value / props.week.capacity_hours) * 100) : 0))
const overbooked = computed(() => plannedHours.value > props.week.capacity_hours)
const plannerName = computed(() => meta.users.find((person) => person.user === props.week.plan.planned_by)?.full_name || props.week.plan.planned_by)

function newKey() {
	return Math.random().toString(36).slice(2, 12)
}

function addGoal() {
	goals.value.push({ key: newKey(), title: '', note: '', planned_hours: 0, done: 0 })
	dirty.value = true
}

function removeGoal(index) {
	const [goal] = goals.value.splice(index, 1)
	// Its tasks stay in the plan, on their own.
	for (const item of items.value) if (item.goal === goal.key) item.goal = null
	dirty.value = true
}

function addTask(name, goal = null) {
	const card = pool.value.find((candidate) => candidate.name === name)
	if (!card || inPlan.value.has(name)) return
	items.value.push({ ...card, planned_hours: card.suggested_hours ?? 1, goal })
	dirty.value = true
}

function removeTask(item) {
	items.value = items.value.filter((row) => row.name !== item.name)
	dirty.value = true
}

function addOptions(card) {
	return [
		{ label: 'On its own', icon: 'lucide-square-check', onClick: () => addTask(card.name) },
		...goals.value.filter((goal) => goal.title).map((goal) => ({ label: `Under “${goal.title}”`, icon: 'lucide-target', onClick: () => addTask(card.name, goal.key) })),
	]
}

// A task thought of while planning is created for this person and lands in the
// goal straight away; the plan is saved so the new task is not lost on leaving.
function newTask(goal, subject = '') {
	openCreateTask(
		{ assignee: props.week.user, subject },
		{
			onCreated: (card) => {
				created.value.push({ ...card, suggested_hours: card.size_minutes ? card.size_minutes / 60 : 1 })
				addTask(card.name, goal.key)
				if (subject && goal.planned_hours) {
					items.value.find((item) => item.name === card.name).planned_hours = goal.planned_hours
					goal.planned_hours = 0
				}
				save()
			},
		},
	)
}

function save() {
	emit('save', {
		goals: goals.value.filter((goal) => goal.title.trim()),
		items: items.value.map((item) => ({ task: item.name, planned_hours: Number(item.planned_hours || 0), goal: item.goal || null })),
		note: note.value,
	})
}
</script>
