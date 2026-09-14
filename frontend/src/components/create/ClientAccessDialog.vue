<template>
	<Dialog v-model="open" :options="{ title: `Client access · ${customerName}`, size: 'xl' }">
		<template #body-content>
			<div class="flex flex-col gap-5">
				<p class="text-sm text-ink-gray-6">
					People here can log in to see {{ customerName }}'s tasks and approve finished work. They never see other clients or your internal review notes.
				</p>

				<div v-if="access.data && !access.data.email_ready" class="flex items-start gap-2 rounded-md bg-surface-amber-2 px-3 py-2 text-sm text-ink-amber-3" role="status">
					<Icon icon="triangle-alert" class="mt-0.5 size-4 shrink-0" />
					<span>
						Email isn't set up on this site, so invites can't be emailed.
						{{ access.data.can_share_links ? 'Invite them, then copy a set-password link and send it yourself.' : 'Invite them, then ask a System Manager for a set-password link.' }}
					</span>
				</div>

				<SkeletonList v-if="access.status === 'loading'" :rows="2" />
				<ErrorState v-else-if="access.status === 'error'" :error="access.error" @retry="access.reload" />
				<ul v-else-if="contacts.length" class="divide-y divide-outline-gray-1 rounded-lg border border-outline-gray-2">
					<li v-for="contact in contacts" :key="contact.contact" class="flex flex-wrap items-center gap-3 px-3 py-2.5">
						<Avatar :label="contact.full_name" size="sm" />
						<div class="min-w-0 flex-1">
							<p class="truncate text-sm font-medium text-ink-gray-9">{{ contact.full_name }}</p>
							<p class="truncate text-xs text-ink-gray-5">{{ contact.email || 'No email on file' }}</p>
						</div>
						<Chip :tone="STATUS[contact.status].tone" :label="STATUS[contact.status].label" />
						<div class="flex flex-wrap gap-1.5">
							<Button
								v-if="inviteLabel(contact)"
								size="sm"
								:label="inviteLabel(contact)"
								:loading="busy === `invite:${contact.email}`"
								@click="invite(contact.email, contact.full_name)"
							/>
							<Button
								v-if="canCopyLink(contact)"
								size="sm"
								variant="ghost"
								icon-left="copy"
								label="Set-password link"
								:loading="busy === `link:${contact.email}`"
								@click="showLink(contact.email)"
							/>
						</div>
						<div v-if="shared?.email === contact.email" class="flex w-full flex-col gap-1">
							<input
								:id="`setup-link-${contact.contact}`"
								:value="shared.link"
								readonly
								class="w-full rounded border-outline-gray-2 bg-surface-gray-1 px-2 py-1 font-mono text-xs text-ink-gray-8"
								aria-label="Set-password link"
								@focus="$event.target.select()"
							/>
							<p class="text-xs text-ink-gray-5">
								{{ shared.copied ? 'Copied.' : 'Select the link and copy it.' }} Send it to {{ contact.full_name }} privately — it signs them in once, and making a new link cancels this one.
							</p>
						</div>
					</li>
				</ul>
				<p v-else class="text-sm text-ink-gray-5">No one from {{ customerName }} has access yet.</p>

				<form class="flex flex-col gap-3 rounded-lg border border-dashed border-outline-gray-3 p-3" @submit.prevent="inviteNew">
					<p class="text-sm font-medium text-ink-gray-8">Invite someone new</p>
					<div class="grid gap-3 sm:grid-cols-2">
						<FormControl v-model="newName" label="Name" placeholder="Priya Sharma" />
						<FormControl v-model="newEmail" type="email" label="Work email" placeholder="priya@client.com" />
					</div>
					<div class="flex justify-end">
						<Button variant="solid" label="Invite" icon-left="user-plus" :disabled="!newEmailValid" :loading="busy === 'invite:new'" @click="inviteNew" />
					</div>
				</form>
			</div>
		</template>
	</Dialog>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { showToast } from '@/utils/toast'
import { Avatar, Button, Dialog, FormControl } from 'frappe-ui'
import Icon from '@/components/Icon.vue'
import Chip from '@/components/ui/Chip.vue'
import ErrorState from '@/components/ui/ErrorState.vue'
import SkeletonList from '@/components/ui/SkeletonList.vue'
import { call, get } from '@/api'
import { useQuery } from '@/composables/useQuery'

const STATUS = {
	active: { label: 'Has logged in', tone: 'green' },
	invited: { label: 'Invited · not logged in yet', tone: 'amber' },
	no_login: { label: 'No login', tone: 'gray' },
	disabled: { label: 'Login disabled', tone: 'red' },
	team_member: { label: 'Team member account', tone: 'blue' },
	no_email: { label: 'No email', tone: 'gray' },
}

const props = defineProps({
	customer: { type: String, required: true },
	customerName: { type: String, required: true },
})
const open = defineModel('open', { type: Boolean, default: false })

const access = useQuery('ob_projects.api.client_access.get_client_access', () => ({ customer: props.customer }), {
	enabled: () => open.value,
})

const contacts = computed(() => access.data?.contacts || [])
const busy = ref(null)
const shared = ref(null)
const newName = ref('')
const newEmail = ref('')
const newEmailValid = computed(() => /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(newEmail.value.trim()))

watch(open, (isOpen) => {
	if (isOpen) return
	shared.value = null
	newName.value = ''
	newEmail.value = ''
})

function inviteLabel(contact) {
	const emailReady = access.data?.email_ready
	if (contact.status === 'no_login') return 'Invite'
	if (contact.status === 'disabled') return 'Re-enable and invite'
	if (contact.status === 'invited' && emailReady) return 'Resend invite'
	if (contact.status === 'active' && emailReady) return 'Send password reset'
	return null
}

function canCopyLink(contact) {
	return access.data?.can_share_links && ['invited', 'active'].includes(contact.status)
}

async function invite(email, fullName, key = `invite:${email}`) {
	busy.value = key
	try {
		const result = await call('ob_projects.api.client_access.invite_client_contact', {
			customer: props.customer,
			email,
			full_name: fullName,
		})
		showToast({
			title: result.email_sent ? `Invite emailed to ${email}` : `Login ready for ${email}`,
			text: result.email_sent ? undefined : access.data?.can_share_links ? 'Share a set-password link with them.' : 'Ask a System Manager for a set-password link.',
			icon: 'check',
		})
		await access.reload()
		return true
	} catch (error) {
		showToast({ title: "Couldn't invite them", text: error.message, icon: 'x', iconClasses: 'text-ink-red-4' })
		return false
	} finally {
		busy.value = null
	}
}

async function inviteNew() {
	if (!newEmailValid.value) return
	const email = newEmail.value.trim()
	if (await invite(email, newName.value.trim(), 'invite:new')) {
		newName.value = ''
		newEmail.value = ''
	}
}

async function showLink(email) {
	busy.value = `link:${email}`
	try {
		const { link } = await get('ob_projects.api.client_access.get_client_setup_link', { customer: props.customer, email })
		let copied = false
		try {
			await navigator.clipboard.writeText(link)
			copied = true
		} catch {
			// Clipboard can be blocked; the link stays visible to copy by hand.
		}
		shared.value = { email, link, copied }
	} catch (error) {
		showToast({ title: "Couldn't create the link", text: error.message, icon: 'x', iconClasses: 'text-ink-red-4' })
	} finally {
		busy.value = null
	}
}
</script>
