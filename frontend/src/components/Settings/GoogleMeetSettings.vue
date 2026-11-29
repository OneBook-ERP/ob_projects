<template>
	<SettingsSection
		title="Google Meet"
		description="Calls planned on My Day can get a Google Meet link. The call goes on the organiser's Google Calendar and Google emails the invites."
	>
		<AsyncState :status="status.status" :error="status.error" @retry="status.reload">
			<div v-if="status.data" class="flex flex-col gap-5">
				<section v-if="status.data.can_configure" class="flex flex-col gap-3" aria-labelledby="google-client">
					<h3 id="google-client" class="text-sm-medium text-ink-gray-8">Google sign-in for this site</h3>
					<p class="text-sm text-ink-gray-6">
						Google has no one-click setup for this, so it takes one visit to Google Cloud. Create an OAuth client of type
						<em>Web application</em>, with the Google Calendar API turned on, and add this as an authorised redirect URI:
					</p>
					<div class="flex items-center gap-2 rounded-5 bg-surface-gray-2 px-3 py-2">
						<code class="min-w-0 flex-1 break-all text-xs text-ink-gray-8">{{ status.data.redirect_uri }}</code>
						<Button variant="ghost" icon="lucide-copy" aria-label="Copy the redirect URI" @click="copy(status.data.redirect_uri)" />
					</div>
					<div class="grid gap-3 sm:grid-cols-2">
						<FormControl v-model="clientId" label="Client ID" placeholder="…apps.googleusercontent.com" />
						<FormControl v-model="clientSecret" type="password" label="Client secret" :placeholder="status.data.ready ? 'Saved — type to replace' : ''" />
					</div>
					<Button class="self-start" variant="solid" label="Save" :loading="saving" :disabled="!clientId.trim() || (!status.data.ready && !clientSecret)" @click="save" />
				</section>

				<section class="flex flex-col gap-2 border-t border-outline-gray-2 pt-4" aria-labelledby="my-calendar">
					<h3 id="my-calendar" class="text-sm-medium text-ink-gray-8">Your calendar</h3>
					<p v-if="!status.data.ready" class="text-sm text-ink-gray-5">Waiting for a System Manager to add Google sign-in above.</p>
					<p v-else-if="status.data.connected" class="flex items-center gap-2 text-sm text-ink-gray-7">
						<Icon icon="lucide-circle-check" class="size-4 text-ink-green-5" />
						Connected. Calls you set up go on your Google Calendar.
						<Button variant="ghost" label="Reconnect" :loading="connecting" @click="connect" />
					</p>
					<div v-else class="flex flex-col items-start gap-2">
						<p class="text-sm text-ink-gray-6">Connect once; Google asks you to allow access to your calendar, then brings you back.</p>
						<Button icon-left="lucide-calendar-plus" label="Connect my Google Calendar" :loading="connecting" @click="connect" />
					</div>
				</section>
			</div>
		</AsyncState>
	</SettingsSection>
</template>

<script setup>
import { ref, watch } from 'vue'
import { Button, FormControl, Icon } from 'frappe-ui'
import SettingsSection from '@/components/Settings/SettingsSection.vue'
import AsyncState from '@/components/ui/AsyncState.vue'
import { call } from '@/api'
import { useQuery } from '@/composables/useQuery'
import { showToast } from '@/utils/toast'

const status = useQuery('ob_projects.api.meetings.get_meet_status')
const clientId = ref('')
const clientSecret = ref('')
const saving = ref(false)
const connecting = ref(false)

watch(
	() => status.data?.client_id,
	(value) => (clientId.value = value || ''),
	{ immediate: true },
)

async function save() {
	saving.value = true
	try {
		status.setData(await call('ob_projects.api.meetings.save_google_settings', { client_id: clientId.value, client_secret: clientSecret.value || null }))
		clientSecret.value = ''
		showToast({ title: 'Google sign-in saved', icon: 'lucide-check' })
	} catch (error) {
		toastError("Couldn't save", error)
	} finally {
		saving.value = false
	}
}

async function connect() {
	connecting.value = true
	try {
		const { url } = await call('ob_projects.api.meetings.connect_my_calendar')
		window.location.href = url
	} catch (error) {
		connecting.value = false
		toastError("Couldn't connect", error)
	}
}

async function copy(text) {
	await navigator.clipboard.writeText(text)
	showToast({ title: 'Copied', icon: 'lucide-check' })
}

function toastError(title, error) {
	showToast({ title, text: error?.message || String(error || ''), icon: 'lucide-x', iconClasses: 'text-ink-red-7' })
}
</script>
