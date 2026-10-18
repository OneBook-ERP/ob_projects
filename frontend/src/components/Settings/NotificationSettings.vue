<template>
	<div class="flex flex-col gap-5 p-6">
		<div>
			<h2 class="text-base-semibold text-ink-gray-9">Notifications</h2>
			<p class="mt-1 text-sm text-ink-gray-5">Reviews, send-backs, client decisions and comments on your work.</p>
		</div>
		<SkeletonList v-if="settings.status === 'loading'" :rows="2" />
		<ErrorState v-else-if="settings.status === 'error'" :error="settings.error" @retry="settings.reload" />
		<div v-else class="flex flex-col gap-4">
			<Switch
				:model-value="Boolean(settings.data.enabled)"
				label="Notify me in OB Projects"
				description="The bell in the sidebar, plus a pop-up while the app is open."
				:disabled="saving"
				@update:model-value="(value) => save({ enabled: value })"
			/>
			<Switch
				:model-value="Boolean(settings.data.email_enabled)"
				label="Email me as well"
				:description="settings.data.email_ready ? `Sent to ${session.user}.` : 'Email isn\'t set up on this site yet, so nothing will be sent until it is.'"
				:disabled="saving || !settings.data.enabled"
				@update:model-value="(value) => save({ email_enabled: value })"
			/>
		</div>
	</div>
</template>

<script setup>
import { ref } from 'vue'
import { showToast } from '@/utils/toast'
import { Switch } from 'frappe-ui'
import ErrorState from '@/components/ui/ErrorState.vue'
import SkeletonList from '@/components/ui/SkeletonList.vue'
import { call } from '@/api'
import { useQuery } from '@/composables/useQuery'
import { session } from '@/stores/session'

const settings = useQuery('ob_projects.api.notifications.get_notification_settings')
const saving = ref(false)

async function save(change) {
	saving.value = true
	try {
		const next = { enabled: settings.data.enabled, email_enabled: settings.data.email_enabled, ...change }
		settings.setData(await call('ob_projects.api.notifications.set_notification_settings', next))
	} catch (error) {
		showToast({ title: "Couldn't save your notification settings", text: error.message, icon: 'lucide-x', iconClasses: 'text-ink-red-7' })
	} finally {
		saving.value = false
	}
}
</script>
