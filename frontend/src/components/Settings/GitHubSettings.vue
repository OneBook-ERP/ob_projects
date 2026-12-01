<template>
	<SettingsSection
		title="GitHub"
		description="Commits and pushes on each project's Code tab, issues for coding tasks, and pull requests and releases on the tasks they belong to. This site creates its own GitHub App: connect, approve it on GitHub, and the webhook is set up for you."
	>
		<AsyncState :status="status.status" :error="status.error" @retry="status.reload">
			<template v-if="status.data">
				<div v-if="!status.data.created" class="flex flex-col gap-3">
					<div class="flex flex-wrap items-end gap-2">
						<div class="w-64">
							<FormControl v-model="organization" label="GitHub organisation" placeholder="OneBook-ERP" />
						</div>
						<Button variant="solid" icon-left="lucide-git-branch" label="Connect GitHub" :loading="connecting" :disabled="!organization.trim()" @click="connect" />
					</div>
					<p class="text-sm text-ink-gray-5">
						GitHub opens with the app ready to create. Approve it, then pick the repositories it may read. It reads code, opens and closes
						issues for tasks, sees pull requests and releases, and receives them at <code class="break-all text-xs">{{ status.data.webhook_url }}</code>, which must be reachable from the internet.
					</p>
				</div>

				<div v-else class="flex flex-col gap-4">
					<dl class="grid gap-3 sm:grid-cols-2">
						<div>
							<dt class="text-xs text-ink-gray-5">Organisation</dt>
							<dd class="text-base text-ink-gray-9">{{ status.data.organization }}</dd>
						</div>
						<div>
							<dt class="text-xs text-ink-gray-5">App</dt>
							<dd class="text-base">
								<a :href="status.data.app_url" target="_blank" rel="noopener" class="text-ink-gray-9 underline">{{ status.data.app_slug }}</a>
							</dd>
						</div>
						<div>
							<dt class="text-xs text-ink-gray-5">Connected</dt>
							<dd class="text-base text-ink-gray-9">
								{{ status.data.connected_by?.full_name || '—' }}<template v-if="status.data.connected_on"> · {{ formatDate(status.data.connected_on) }}</template>
							</dd>
						</div>
						<div>
							<dt class="text-xs text-ink-gray-5">Last push received</dt>
							<dd class="text-base text-ink-gray-9">{{ status.data.last_delivery_on ? timeAgo(status.data.last_delivery_on) : 'None yet' }}</dd>
						</div>
					</dl>

					<div v-if="!status.data.installed" class="flex flex-wrap items-center gap-3 rounded-5 bg-surface-amber-1 px-3 py-2 text-sm text-ink-amber-6">
						<Icon icon="lucide-triangle-alert" class="size-4" />
						The app exists but is not installed on the organisation yet, so no pushes arrive.
						<a :href="status.data.install_url" class="font-medium underline">Install it on GitHub</a>
					</div>

					<div v-if="status.data.missing_permissions?.length" class="flex flex-col gap-2 rounded-5 bg-surface-amber-1 px-3 py-2 text-sm text-ink-amber-6" role="status">
						<p class="flex items-center gap-2 font-medium">
							<Icon icon="lucide-triangle-alert" class="size-4" />
							The app is missing something it needs: {{ missingText }}.
						</p>
						<ol class="list-decimal pl-9 text-ink-gray-8">
							<li>
								<a :href="status.data.permissions_url" target="_blank" rel="noopener" class="font-medium underline">Open the app's permissions on GitHub</a>.
								Set <b>Issues</b> to Read and write and <b>Pull requests</b> to Read-only.
							</li>
							<li>Under <b>Subscribe to events</b>, tick Issues, Issue comment, Pull request and Release. Save.</li>
							<li>GitHub then asks the organisation to accept the new permissions. Accept, and this note goes away.</li>
						</ol>
					</div>

					<div class="flex flex-wrap gap-2">
						<Button v-if="status.data.installed" icon-left="lucide-refresh-cw" label="Fetch the last 30 days" :loading="syncing" @click="sync" />
						<Button v-if="status.data.installed" icon-left="lucide-settings" label="Choose repositories on GitHub" :link="status.data.install_url" />
						<Button class="ml-auto" theme="red" variant="subtle" icon-left="lucide-unplug" label="Disconnect" :loading="disconnecting" @click="disconnect" />
					</div>
					<p class="text-sm text-ink-gray-5">Disconnecting forgets the app here. Delete it on GitHub too if it is no longer wanted.</p>

					<GitHubPeople />
				</div>
			</template>
		</AsyncState>
	</SettingsSection>
</template>

<script setup>
import { computed, ref } from 'vue'
import { Button, FormControl, Icon } from 'frappe-ui'
import GitHubPeople from '@/components/Settings/GitHubPeople.vue'
import SettingsSection from '@/components/Settings/SettingsSection.vue'
import AsyncState from '@/components/ui/AsyncState.vue'
import { call } from '@/api'
import { useQuery } from '@/composables/useQuery'
import { formatDate, timeAgo } from '@/design/dates'
import { showToast } from '@/utils/toast'

const status = useQuery('ob_projects.api.github.get_github_status')
const organization = ref('OneBook-ERP')
const LABELS = { issues: 'Issues permission', pull_requests: 'Pull requests permission', 'event:issue_comment': 'Issue comment event', 'event:issues': 'Issues event', 'event:pull_request': 'Pull request event', 'event:release': 'Release event', 'event:push': 'Push event' }
const missingText = computed(() => (status.data?.missing_permissions || []).map((name) => LABELS[name] || name).join(', '))
const connecting = ref(false)
const syncing = ref(false)
const disconnecting = ref(false)

// GitHub creates an app from a manifest only when it is posted by the browser as a form.
async function connect() {
	connecting.value = true
	try {
		const { action, manifest } = await call('ob_projects.api.github.start_connection', { organization: organization.value })
		const form = document.createElement('form')
		form.method = 'post'
		form.action = action
		const input = document.createElement('input')
		input.type = 'hidden'
		input.name = 'manifest'
		input.value = manifest
		form.appendChild(input)
		document.body.appendChild(form)
		form.submit()
	} catch (error) {
		connecting.value = false
		toastError("Couldn't start the connection", error)
	}
}

async function sync() {
	syncing.value = true
	try {
		await call('ob_projects.api.github.sync_now')
		showToast({ title: 'Fetching history', text: 'Commits appear on the projects in a minute or two.', icon: 'lucide-check' })
	} catch (error) {
		toastError("Couldn't start the fetch", error)
	} finally {
		syncing.value = false
	}
}

async function disconnect() {
	disconnecting.value = true
	try {
		status.setData(await call('ob_projects.api.github.disconnect'))
	} catch (error) {
		toastError("Couldn't disconnect", error)
	} finally {
		disconnecting.value = false
	}
}

function toastError(title, error) {
	showToast({ title, text: error?.message || String(error || ''), icon: 'lucide-x', iconClasses: 'text-ink-red-7' })
}
</script>
