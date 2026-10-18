<template>
	<div class="flex flex-col gap-5">
		<form class="flex flex-col gap-2" @submit.prevent>
			<RichTextEditor
				:key="editorKey"
				v-model="draft"
				compact
				:hint="false"
				:placeholder="detail.is_internal ? 'Write a comment…' : 'Ask a question or leave a note for the team…'"
			/>
			<div class="flex justify-end">
				<Button variant="solid" label="Comment" :disabled="isBlank" :loading="posting" @click="post" />
			</div>
		</form>

		<ol v-if="entries.length" class="flex flex-col">
			<li v-for="entry in entries" :key="entry.key" class="relative flex gap-3 pb-5 last:pb-0">
				<span class="absolute bottom-0 left-[11px] top-7 w-px bg-surface-gray-3" aria-hidden="true" />
				<template v-if="entry.kind === 'comment'">
					<UserAvatar :person="entry.author" size="sm" class="relative" />
					<div class="min-w-0 flex-1">
						<p class="text-sm text-ink-gray-5">
							<span class="font-medium text-ink-gray-8">{{ entry.author?.full_name || entry.comment_email }}</span>
							· <time :datetime="entry.at" :title="formatDateTime(entry.at)">{{ timeAgo(entry.at) }}</time>
						</p>
						<div class="prose prose-sm mt-1 max-w-none rounded-5 bg-surface-gray-1 px-3 py-2 text-ink-gray-8" v-html="entry.content" />
					</div>
				</template>
				<template v-else>
					<span class="relative mt-0.5 grid size-6 shrink-0 place-items-center rounded-full bg-surface-base ring-1 ring-outline-gray-2">
						<span :class="['size-2 rounded-full', statusMeta(entry.to_status).dot]" />
					</span>
					<div class="min-w-0 flex-1 text-base text-ink-gray-6">
						<p>
							<span class="font-medium text-ink-gray-8">{{ entry.actor_info?.full_name || entry.actor }}</span>
							{{ describe(entry) }}
							· <time :datetime="entry.at" :title="formatDateTime(entry.at)" class="text-sm text-ink-gray-5">{{ timeAgo(entry.at) }}</time>
						</p>
						<blockquote v-if="showReason(entry)" class="mt-1 border-l-2 border-outline-gray-3 pl-2 text-ink-gray-7">
							{{ entry.reason }}
						</blockquote>
						<!-- What was wrong, as the reviewer saw it. -->
						<ShotStrip :shots="entry.attachments || []" />
					</div>
				</template>
			</li>
		</ol>
		<p v-else class="text-base text-ink-gray-5">No activity yet.</p>
	</div>
</template>

<script setup>
import { computed, ref } from 'vue'
import { showToast } from '@/utils/toast'
import { Button } from 'frappe-ui'
import RichTextEditor from '@/components/ui/RichTextEditor.vue'
import ShotStrip from './ShotStrip.vue'
import UserAvatar from '@/components/ui/UserAvatar.vue'
import { callForTask } from '@/api'
import { emitChange } from '@/realtime'
import { formatDateTime, timeAgo } from '@/design/dates'
import { statusLabel, statusMeta } from '@/design/status'

const props = defineProps({ detail: { type: Object, required: true } })

const draft = ref('')
const posting = ref(false)
const editorKey = ref(0)

const isBlank = computed(() => !draft.value.replace(/<[^>]*>/g, '').trim())

const entries = computed(() =>
	[
		...props.detail.comments.map((comment) => ({ ...comment, kind: 'comment', key: comment.name, at: comment.creation })),
		...props.detail.cycle_log.map((log) => ({ ...log, kind: 'transition', key: log.name, at: log.timestamp })),
	].sort((a, b) => String(b.at).localeCompare(String(a.at))),
)

function describe(entry) {
	const forClient = !props.detail.is_internal
	const to = statusLabel(entry.to_status, { forClient })
	if (entry.to_status === 'Owner Rejected') return 'sent it back for changes'
	if (entry.to_status === 'Client Rejected') return 'requested changes'
	if (entry.to_status === 'Client Approved') return 'approved it'
	return entry.from_status ? `moved it to ${to}` : `set it to ${to}`
}

// Internal review feedback stays internal; clients see only their own notes.
function showReason(entry) {
	return entry.reason && (props.detail.is_internal || entry.actor_role === 'Client')
}

async function post() {
	if (isBlank.value || posting.value) return
	posting.value = true
	try {
		await callForTask(props.detail.task.name, 'ob_projects.api.tasks.add_comment', { task_name: props.detail.task.name, content: draft.value })
		draft.value = ''
		editorKey.value += 1
		emitChange('task', props.detail.task.name)
	} catch (error) {
		showToast({ title: "Couldn't post the comment", text: error.message, icon: 'lucide-x', iconClasses: 'text-ink-red-7' })
	} finally {
		posting.value = false
	}
}
</script>
