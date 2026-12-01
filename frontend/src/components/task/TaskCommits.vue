<template>
	<section v-if="issue || detail.commits?.length || detail.can_open_issue" class="mt-5 flex flex-col gap-3" aria-labelledby="task-github">
		<div class="flex items-center justify-between gap-2">
			<h3 id="task-github" class="text-sm-medium text-ink-gray-6">GitHub</h3>
			<Button v-if="!issue && detail.can_open_issue" variant="ghost" icon-left="lucide-circle-dot" label="Open an issue" :loading="opening" @click="openIssue" />
			<Button v-if="issue" variant="ghost" icon="lucide-refresh-cw" label="Check GitHub for linked pull requests" :loading="refreshing" @click="refresh" />
		</div>

		<a v-if="issue" :href="issue.url" target="_blank" rel="noopener" class="flex items-center gap-2 rounded-5 border border-outline-gray-2 px-3 py-2 hover:bg-surface-gray-1">
			<Icon :icon="issue.state === 'Open' ? 'lucide-circle-dot' : 'lucide-circle-check'" :class="['size-4 shrink-0', issue.state === 'Open' ? 'text-ink-green-6' : 'text-ink-violet-6']" />
			<span class="min-w-0 flex-1 truncate text-sm text-ink-gray-9">{{ issue.repository }}#{{ issue.number }}</span>
			<Chip :tone="issue.state === 'Open' ? 'green' : 'gray'" :label="stateLabel" />
		</a>

		<ol v-if="steps.length" class="flex flex-col gap-1.5" aria-label="How the work went">
			<li v-for="step in steps" :key="step.key" class="flex items-baseline gap-2 text-sm">
				<Icon :icon="step.icon" class="size-3.5 shrink-0 translate-y-0.5 text-ink-gray-5" />
				<span class="text-ink-gray-8">{{ step.label }}</span>
				<span class="text-ink-gray-5">{{ formatDate(step.at, { day: 'numeric', month: 'short' }) }}, {{ formatTime(step.at) }}</span>
				<span v-if="step.after" class="ml-auto shrink-0 text-xs tabular-nums text-ink-gray-5" :title="`Since ${step.since}`">+{{ step.after }}</span>
			</li>
		</ol>

		<ul v-if="detail.commits?.length" class="divide-y divide-outline-gray-1 rounded-5 border border-outline-gray-2">
			<li v-for="commit in detail.commits" :key="commit.sha" class="flex items-center gap-2 px-3 py-2">
				<Icon icon="lucide-git-commit-horizontal" class="size-4 shrink-0 text-ink-gray-5" />
				<a :href="commit.url" target="_blank" rel="noopener" class="min-w-0 flex-1 truncate text-sm text-ink-gray-8 hover:underline" :title="commit.message">
					{{ (commit.message || '').split('\n', 1)[0] }}
				</a>
				<Chip v-if="commit.released_in" tone="violet" :label="commit.released_in" />
				<span class="shrink-0 text-xs text-ink-gray-5">{{ commit.author_name }} · {{ timeAgo(commit.committed_at) }}</span>
			</li>
		</ul>
		<p v-else-if="issue" class="text-sm text-ink-gray-5">No commits yet. Commits that mention #{{ issue.number }} or {{ detail.task.name }} show here.</p>
	</section>
</template>

<script setup>
import { computed, ref } from 'vue'
import { Button, Icon } from 'frappe-ui'
import Chip from '@/components/ui/Chip.vue'
import { call } from '@/api'
import { formatDate, formatTime, parseDate, timeAgo } from '@/design/dates'
import { emitChange } from '@/realtime'
import { showToast } from '@/utils/toast'

// The task's issue and commits. Commits find a task by naming it ("TASK-2026-01234: fix
// totals") or its issue ("#42"); the steps below say how long each stage took.
const props = defineProps({ detail: { type: Object, required: true } })
const opening = ref(false)
const refreshing = ref(false)

async function refresh() {
	refreshing.value = true
	try {
		await call('ob_projects.api.github_issues.refresh_issue', { task_name: props.detail.task.name })
		emitChange('task', props.detail.task.name)
	} catch (error) {
		showToast({ title: "Couldn't check GitHub", text: error.message, icon: 'lucide-x', iconClasses: 'text-ink-red-7' })
	} finally {
		refreshing.value = false
	}
}

const issue = computed(() => props.detail.github?.issue || null)
const stateLabel = computed(() => {
	if (issue.value.state === 'Open') return 'Open'
	return issue.value.state_reason === 'not_planned' ? 'Closed · not planned' : 'Closed'
})

const STEPS = [
	{ key: 'opened_on', label: 'Issue opened', icon: 'lucide-circle-dot' },
	{ key: 'first_commit_on', label: 'First commit', icon: 'lucide-git-commit-horizontal' },
	{ key: 'merged_on', label: 'Pull request merged', icon: 'lucide-git-merge' },
	{ key: 'closed_on', label: 'Issue closed', icon: 'lucide-circle-check' },
	{ key: 'released_on', label: 'Released', icon: 'lucide-rocket' },
]

const steps = computed(() => {
	const timeline = props.detail.github?.timeline
	if (!timeline) return []
	const shown = []
	for (const step of STEPS) {
		const at = timeline[step.key]
		if (!at) continue
		const previous = shown.at(-1)
		shown.push({
			...step,
			label: step.key === 'released_on' ? `Released in ${timeline.released_in}` : step.label,
			at,
			after: previous ? span(parseDate(previous.at), parseDate(at)) : null,
			since: previous?.label.toLowerCase(),
		})
	}
	return shown
})

// Wall-clock time between two stages, at the scale that reads best.
function span(from, to) {
	const minutes = Math.max(0, Math.round((to - from) / 60000))
	if (minutes < 60) return `${minutes}m`
	const hours = minutes / 60
	if (hours < 48) return `${Math.round(hours)}h`
	return `${Math.round(hours / 24)}d`
}

async function openIssue() {
	opening.value = true
	try {
		const result = await call('ob_projects.api.github_issues.open_issue', { task_name: props.detail.task.name })
		showToast({ title: `Opened ${result.issue.repository}#${result.issue.number}`, icon: 'lucide-check' })
		emitChange('task', props.detail.task.name)
	} catch (error) {
		showToast({ title: "Couldn't open the issue", text: error.message, icon: 'lucide-x', iconClasses: 'text-ink-red-7' })
	} finally {
		opening.value = false
	}
}
</script>
