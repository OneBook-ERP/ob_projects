<template>
	<section v-if="detail.commits?.length" class="mt-5 flex flex-col gap-2" aria-labelledby="task-commits">
		<h3 id="task-commits" class="text-sm-medium text-ink-gray-6">Commits</h3>
		<ul class="divide-y divide-outline-gray-1 rounded-5 border border-outline-gray-2">
			<li v-for="commit in detail.commits" :key="commit.sha" class="flex items-center gap-2 px-3 py-2">
				<Icon icon="lucide-git-commit-horizontal" class="size-4 shrink-0 text-ink-gray-5" />
				<a :href="commit.url" target="_blank" rel="noopener" class="min-w-0 flex-1 truncate text-sm text-ink-gray-8 hover:underline" :title="commit.message">
					{{ (commit.message || '').split('\n', 1)[0] }}
				</a>
				<span class="shrink-0 text-xs text-ink-gray-5">{{ commit.author_name }} · {{ timeAgo(commit.committed_at) }}</span>
			</li>
		</ul>
	</section>
</template>

<script setup>
import { Icon } from 'frappe-ui'
import { timeAgo } from '@/design/dates'

// Commits whose message names this task, e.g. "TASK-2026-01234: fix totals".
defineProps({ detail: { type: Object, required: true } })
</script>
