<template>
	<div class="flex h-full min-h-0 flex-col">
		<PageHeader :title="title" :subtitle="subtitle">
			<template #controls>
				<TabButtons v-model="tab" :options="tabs" />
				<div class="flex items-center gap-1">
					<Button variant="ghost" icon="lucide-chevron-left" label="Previous week" @click="shift(-7)" />
					<Button :label="isThisWeek ? 'This week' : 'Back to this week'" :disabled="isThisWeek" @click="goTo(null)" />
					<Button variant="ghost" icon="lucide-chevron-right" label="Next week" @click="shift(7)" />
				</div>
				<TeamScopeChip v-if="tab === 'team'" />
				<div v-else-if="session.can_manage" class="w-56 2xl:w-72">
					<Picker :model-value="person" :options="userOptions()" placeholder="Me" @update:model-value="pickPerson" />
				</div>
			</template>
		</PageHeader>

		<div class="min-h-0 flex-1 overflow-auto">
			<div class="mx-auto max-w-5xl 2xl:max-w-6xl px-4 py-5 sm:px-6">
				<TeamWeek v-if="tab === 'team'" :week-start="weekStart" @open="openPerson" />
				<AsyncState v-else :status="week.status" :error="week.error" @retry="week.reload">
					<WeekPlanEditor v-if="tab === 'plan'" :week="week.data" :saving="saving" @save="savePlan" />
					<WeekReview v-else :week="week.data" :saving="saving" @review="saveReview" @carry="carry" @mark="markGoal" />
				</AsyncState>
			</div>
		</div>
	</div>
</template>

<script setup>
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Button, TabButtons } from 'frappe-ui'
import TeamScopeChip from '@/components/shell/TeamScopeChip.vue'
import AsyncState from '@/components/ui/AsyncState.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import Picker from '@/components/ui/Picker.vue'
import TeamWeek from '@/components/week/TeamWeek.vue'
import WeekPlanEditor from '@/components/week/WeekPlanEditor.vue'
import WeekReview from '@/components/week/WeekReview.vue'
import { call } from '@/api'
import { useQuery } from '@/composables/useQuery'
import { addDays, formatDate, todayISO } from '@/design/dates'
import { useMeta, userOptions } from '@/stores/meta'
import { session } from '@/stores/session'
import { showToast } from '@/utils/toast'

if (session.can_manage) useMeta()

const route = useRoute()
const router = useRouter()

const tabs = computed(() => [
	{ label: 'Plan', value: 'plan' },
	{ label: 'Review', value: 'review' },
	...(session.can_manage ? [{ label: 'Team', value: 'team' }] : []),
])
const tab = computed({
	get: () => route.query.tab || 'plan',
	set: (value) => router.replace({ query: { ...route.query, tab: value === 'plan' ? undefined : value } }),
})
const person = computed(() => route.query.user || null)
const thisWeek = mondayOf(todayISO())
const weekStart = computed(() => mondayOf(route.query.week || todayISO()))
const isThisWeek = computed(() => weekStart.value === thisWeek)

const week = useQuery('ob_projects.api.week_plans.get_week', () => ({ user: person.value, week: weekStart.value }), {
	enabled: () => tab.value !== 'team',
})
const saving = ref(false)

const title = computed(() => {
	if (tab.value === 'team') return "The team's week"
	return person.value && week.data?.person ? `${week.data.person.full_name}'s week` : 'My Week'
})
const subtitle = computed(() => {
	const end = week.data?.week_end || addDays(weekStart.value, 5)
	return `${formatDate(weekStart.value)} – ${formatDate(end)}`
})

function mondayOf(iso) {
	const date = new Date(`${iso}T00:00:00`)
	return addDays(iso, -((date.getDay() + 6) % 7))
}

function goTo(iso) {
	router.replace({ query: { ...route.query, week: iso && iso !== thisWeek ? iso : undefined } })
}

function shift(days) {
	goTo(addDays(weekStart.value, days))
}

function pickPerson(user) {
	router.replace({ query: { ...route.query, user: user || undefined } })
}

function openPerson(user) {
	router.replace({ query: { ...route.query, user, tab: undefined } })
}

async function run(method, params, done) {
	saving.value = true
	try {
		week.setData(await call(method, { user: person.value, week: weekStart.value, ...params }))
		showToast({ title: done, icon: 'lucide-check' })
	} catch (error) {
		showToast({ title: "Couldn't save", text: error.message, icon: 'lucide-x', iconClasses: 'text-ink-red-7' })
	} finally {
		saving.value = false
	}
}

function savePlan({ goals, items, note }) {
	run('ob_projects.api.week_plans.save_week_plan', { goals: JSON.stringify(goals), items: JSON.stringify(items), note }, 'Plan saved')
}

function markGoal(key, done) {
	run('ob_projects.api.week_plans.mark_goal', { key, done: done ? 1 : 0 }, done ? 'Goal done' : 'Goal reopened')
}

function saveReview(note) {
	run('ob_projects.api.week_plans.save_week_review', { review_note: note }, 'Review saved')
}

async function carry() {
	await run('ob_projects.api.week_plans.carry_over', {}, 'Carried into next week')
	// Land on next week's plan, where the carried work now sits.
	router.replace({ query: { ...route.query, week: addDays(weekStart.value, 7), tab: undefined } })
}
</script>
