<template>
	<div class="min-h-0 flex-1 overflow-auto">
		<ErrorState v-if="code.status === 'error'" :error="code.error" @retry="code.reload" />
		<SkeletonList v-else-if="code.status === 'loading'" :rows="6" />
		<div v-else-if="code.data" class="mx-auto flex max-w-7xl flex-col gap-5 p-4 sm:p-6">
			<p v-if="!code.data.connected" class="flex flex-wrap items-center gap-2 rounded-5 bg-surface-gray-2 px-3 py-2 text-sm text-ink-gray-6" role="status">
				<Icon icon="lucide-unplug" class="size-4" />
				GitHub is not connected, so no new pushes arrive.
				<button v-if="session.is_system_manager" type="button" class="font-medium underline" @click="openSettings('github')">Connect it in Settings</button>
				<span v-else>A System Manager connects it in Settings.</span>
			</p>

			<section class="flex flex-wrap items-center gap-2" aria-label="Repositories">
				<span class="text-sm text-ink-gray-5">Repositories</span>
				<a
					v-for="repository in code.data.repositories"
					:key="repository"
					:href="`https://github.com/${repository}`"
					target="_blank"
					rel="noopener"
					class="inline-flex items-center gap-1.5 rounded-5 border border-outline-gray-2 px-2 py-1 text-sm text-ink-gray-8 hover:bg-surface-gray-2"
				>
					<Icon icon="lucide-git-branch" class="size-3.5 text-ink-gray-5" />
					{{ repository }}
				</a>
				<span v-if="!code.data.repositories.length" class="text-sm text-ink-gray-5">None linked yet.</span>
				<Button v-if="code.data.can_edit" variant="ghost" icon-left="lucide-pencil" label="Change" @click="editRepositories" />
				<Button v-if="code.data.repositories.length && code.data.connected" variant="ghost" icon-left="lucide-refresh-cw" label="Fetch history" :loading="syncing" @click="sync" />
			</section>

			<EmptyState
				v-if="!code.data.commits.length"
				icon="lucide-git-commit-horizontal"
				title="No commits in the last 30 days"
				:message="code.data.repositories.length ? 'Pushes to the linked repositories show here as they happen.' : 'Link this project\'s repositories to see its commits.'"
			/>
			<div v-else class="grid gap-5 lg:grid-cols-5">
				<section class="min-w-0 rounded-6 border border-outline-gray-2 lg:col-span-3" aria-labelledby="commits">
					<header class="flex items-baseline justify-between border-b border-outline-gray-2 px-4 py-3">
						<h3 id="commits" class="text-base-semibold text-ink-gray-8">Commits</h3>
						<span class="text-sm text-ink-gray-5">Last 30 days · {{ code.data.commits.length }}</span>
					</header>
					<template v-for="day in days" :key="day.date">
						<h4 class="sticky top-0 bg-surface-gray-1 px-4 py-1.5 text-xs-medium text-ink-gray-6">{{ formatDate(day.date, { weekday: 'short', day: 'numeric', month: 'short' }) }}</h4>
						<ul class="divide-y divide-outline-gray-1">
							<li v-for="commit in day.commits" :key="commit.sha" class="flex items-start gap-3 px-4 py-2.5">
								<UserAvatar :person="commit.person || { full_name: commit.github_login || commit.author_name }" />
								<div class="min-w-0 flex-1">
									<a :href="commit.url" target="_blank" rel="noopener" class="block truncate text-sm text-ink-gray-9 hover:underline" :title="commit.message">{{ commit.title }}</a>
									<p class="flex flex-wrap items-center gap-x-1.5 text-xs text-ink-gray-5">
										<span>{{ commit.person?.full_name || commit.github_login || commit.author_name }}</span>
										<span>· {{ commit.repository.split('/')[1] }}<template v-if="commit.branch">:{{ commit.branch }}</template></span>
										<span>· {{ formatTime(commit.committed_at) }}</span>
										<button v-if="commit.task" type="button" class="truncate text-ink-gray-7 hover:underline" @click="openTask(commit.task)">
											· {{ commit.task_subject || commit.task }}
										</button>
									</p>
								</div>
								<code class="shrink-0 text-xs text-ink-gray-5">{{ commit.sha.slice(0, 7) }}</code>
							</li>
						</ul>
					</template>
				</section>

				<div class="flex min-w-0 flex-col gap-5 lg:col-span-2">
					<section class="flex flex-col gap-3 rounded-6 border border-outline-gray-2 p-4" aria-labelledby="commit-trend">
						<header class="flex items-baseline justify-between gap-2">
							<h3 id="commit-trend" class="text-base-semibold text-ink-gray-8">Commits per week</h3>
							<span class="text-sm text-ink-gray-5">Last 12 weeks</span>
						</header>
						<WeeklyHours :weeks="code.data.weeks" field="commits" title="Commits per week" :unit="(count) => `${count} ${count === 1 ? 'commit' : 'commits'}`" />
						<p class="border-t border-outline-gray-1 pt-3 text-sm text-ink-gray-6">
							Last push: <span class="text-ink-gray-9">{{ code.data.last_push ? timeAgo(code.data.last_push) : 'none received yet' }}</span>
						</p>
					</section>
					<section class="rounded-6 border border-outline-gray-2" aria-labelledby="committers">
						<h3 id="committers" class="border-b border-outline-gray-2 px-4 py-3 text-base-semibold text-ink-gray-8">Who committed</h3>
						<ul class="divide-y divide-outline-gray-1">
							<li v-for="author in code.data.people" :key="author.name" class="flex items-center gap-3 px-4 py-2">
								<UserAvatar :person="author.person || { full_name: author.name }" />
								<span class="min-w-0 flex-1 truncate text-sm text-ink-gray-9">
									{{ author.name }}
									<span v-if="!author.user" class="text-xs text-ink-gray-5" title="Set their GitHub username on their Employee record">· not matched</span>
								</span>
								<span class="shrink-0 text-sm tabular-nums text-ink-gray-8">{{ author.commits }}</span>
							</li>
						</ul>
					</section>
				</div>
			</div>
		</div>

		<Dialog v-model="editing.open" title="Repositories" size="lg">
			<div class="flex flex-col gap-3">
				<Picker v-if="available.length" :model-value="null" :options="availableOptions" placeholder="Add a repository…" @update:model-value="add" />
				<form v-else class="flex gap-2" @submit.prevent="add(typed)">
					<TextInput v-model="typed" class="flex-1" placeholder="OneBook-ERP/repository-name" aria-label="Repository" />
					<Button label="Add" :disabled="!typed.trim()" @click="add(typed)" />
				</form>
				<ul class="divide-y divide-outline-gray-1 rounded-5 border border-outline-gray-2">
					<li v-for="repository in editing.repositories" :key="repository" class="flex items-center gap-2 px-3 py-2 text-sm">
						<Icon icon="lucide-git-branch" class="size-3.5 text-ink-gray-5" />
						<span class="flex-1">{{ repository }}</span>
						<Button variant="ghost" icon="lucide-x" :aria-label="`Remove ${repository}`" @click="editing.repositories = editing.repositories.filter((row) => row !== repository)" />
					</li>
					<li v-if="!editing.repositories.length" class="px-3 py-2 text-sm text-ink-gray-5">None.</li>
				</ul>
				<p class="text-sm text-ink-gray-5">
					A repository can belong to more than one project. Newly added ones fetch their last 30 days. With one repository, development tasks
					open their GitHub issues there; with several, each task picks its own.
				</p>
			</div>
			<template #actions>
				<div class="flex justify-end gap-2">
					<Button label="Cancel" @click="editing.open = false" />
					<Button variant="solid" label="Save" :loading="saving" @click="saveRepositories" />
				</div>
			</template>
		</Dialog>
	</div>
</template>

<script setup>
import { computed, reactive, ref } from 'vue'
import { Button, Dialog, Icon, TextInput } from 'frappe-ui'
import WeeklyHours from '@/components/project/WeeklyHours.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import ErrorState from '@/components/ui/ErrorState.vue'
import Picker from '@/components/ui/Picker.vue'
import SkeletonList from '@/components/ui/SkeletonList.vue'
import UserAvatar from '@/components/ui/UserAvatar.vue'
import { call, get } from '@/api'
import { useQuery } from '@/composables/useQuery'
import { openSettings } from '@/composables/useSettings'
import { useTaskDrawer } from '@/composables/useTaskDrawer'
import { formatDate, formatTime, timeAgo } from '@/design/dates'
import { session } from '@/stores/session'
import { showToast } from '@/utils/toast'

const props = defineProps({ project: { type: String, required: true } })

const { openTask } = useTaskDrawer()
const code = useQuery('ob_projects.api.github.get_project_code', () => ({ project: props.project }))
const syncing = ref(false)
const saving = ref(false)
const typed = ref('')
const available = ref([])
const editing = reactive({ open: false, repositories: [] })

const days = computed(() => {
	const groups = []
	for (const commit of code.data?.commits || []) {
		const date = String(commit.committed_at).slice(0, 10)
		if (groups.at(-1)?.date !== date) groups.push({ date, commits: [] })
		groups.at(-1).commits.push(commit)
	}
	return groups
})
const availableOptions = computed(() =>
	available.value.filter((name) => !editing.repositories.includes(name)).map((name) => ({ label: name, value: name })),
)

async function editRepositories() {
	editing.repositories = [...code.data.repositories]
	editing.open = true
	// What the installed app can see; typed by hand when GitHub is not connected.
	available.value = code.data.connected ? await get('ob_projects.api.github.list_repositories').catch(() => []) : []
}

function add(name) {
	const value = (name || '').trim()
	if (value && !editing.repositories.includes(value)) editing.repositories.push(value)
	typed.value = ''
}

async function saveRepositories() {
	saving.value = true
	try {
		code.setData(await call('ob_projects.api.github.save_project_repositories', { project: props.project, repositories: editing.repositories }))
		editing.open = false
	} catch (error) {
		toastError("Couldn't save the repositories", error)
	} finally {
		saving.value = false
	}
}

async function sync() {
	syncing.value = true
	try {
		await call('ob_projects.api.github.sync_project', { project: props.project })
		showToast({ title: 'Fetching history', text: 'Reload in a minute to see it.', icon: 'lucide-check' })
	} catch (error) {
		toastError("Couldn't start the fetch", error)
	} finally {
		syncing.value = false
	}
}

function toastError(title, error) {
	showToast({ title, text: error?.message || String(error || ''), icon: 'lucide-x', iconClasses: 'text-ink-red-7' })
}
</script>
