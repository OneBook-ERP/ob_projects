<template>
	<Dialog v-model="open" title="Google Meet call" size="lg">
		<template #default>
			<AsyncState :status="status.status" :error="status.error" @retry="status.reload">
				<div v-if="status.data" class="flex flex-col gap-4">
					<template v-if="block?.meet_link">
						<p class="text-base text-ink-gray-7">This call has a Meet link. Everyone invited got it in their calendar.</p>
						<div class="flex items-center gap-2 rounded-5 border border-outline-gray-2 px-3 py-2">
							<Icon icon="lucide-video" class="size-4 text-ink-gray-5" />
							<a :href="block.meet_link" target="_blank" rel="noopener" class="min-w-0 flex-1 truncate text-base text-ink-gray-9 underline">{{ block.meet_link }}</a>
							<Button variant="ghost" icon="lucide-copy" aria-label="Copy the link" @click="copy" />
						</div>
					</template>
					<p v-else-if="!status.data.ready" class="text-base text-ink-gray-7">
						Google isn't set up on this site yet.
						<template v-if="status.data.can_configure">Add it in <button type="button" class="underline" @click="goToSettings">Settings → Google Meet</button>.</template>
						<template v-else>Ask a System Manager to add it in Settings.</template>
					</p>
					<div v-else-if="!status.data.connected" class="flex flex-col items-start gap-3">
						<p class="text-base text-ink-gray-7">Connect your Google Calendar once. Calls you set up then go on your calendar with a Meet link, and Google sends the invites.</p>
						<Button variant="solid" icon-left="lucide-calendar-plus" label="Connect my Google Calendar" :loading="connecting" @click="connect" />
					</div>
					<template v-else>
						<p class="text-sm text-ink-gray-5">{{ when }}. Google adds it to your calendar with a Meet link and emails the invites.</p>
						<PeoplePicker v-model="people" label="Teammates" placeholder="Nobody else" />
						<div class="flex flex-col gap-1.5">
							<span class="text-xs text-ink-gray-5">Client contacts</span>
							<MultiSelect
								class="w-full"
								:options="contactOptions"
								:model-value="contacts"
								:placeholder="contactOptions.length ? 'Nobody from the client' : 'No contacts with an email on this client'"
								:disabled="!contactOptions.length"
								@update:model-value="(value) => (contacts = value)"
							/>
						</div>
					</template>
				</div>
			</AsyncState>
		</template>
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button label="Close" @click="open = false" />
				<Button
					v-if="status.data?.connected && !block?.meet_link"
					variant="solid"
					icon-left="lucide-video"
					label="Create Meet link"
					:loading="creating"
					@click="create"
				/>
			</div>
		</template>
	</Dialog>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { Button, Dialog, Icon, MultiSelect } from 'frappe-ui'
import AsyncState from '@/components/ui/AsyncState.vue'
import PeoplePicker from '@/components/ui/PeoplePicker.vue'
import { call, get } from '@/api'
import { useQuery } from '@/composables/useQuery'
import { openSettings } from '@/composables/useSettings'
import { formatDate, formatTime } from '@/design/dates'
import { showToast } from '@/utils/toast'

const props = defineProps({ block: { type: Object, default: null } })
const emit = defineEmits(['saved'])
const open = defineModel('open', { type: Boolean, default: false })

const status = useQuery('ob_projects.api.meetings.get_meet_status', () => ({}), { enabled: () => open.value })
const people = ref([])
const contacts = ref([])
const contactRows = ref([])
const creating = ref(false)
const connecting = ref(false)

const contactOptions = computed(() => contactRows.value.map((row) => ({ label: `${row.full_name} · ${row.email_id}`, value: row.name })))
const when = computed(() => (props.block ? `${formatDate(props.block.from_time)}, ${formatTime(props.block.from_time)}–${formatTime(props.block.to_time)}` : ''))

watch(open, async (isOpen) => {
	if (!isOpen) return
	people.value = []
	contacts.value = []
	contactRows.value = props.block?.project ? await get('ob_projects.api.meetings.get_invite_contacts', { project: props.block.project }).catch(() => []) : []
})

async function create() {
	creating.value = true
	try {
		const row = await call('ob_projects.api.meetings.add_meet_link', { block: props.block.name, people: people.value, contacts: contacts.value })
		emit('saved', row)
		showToast({ title: 'Meet link created', text: 'The invites are on their way.', icon: 'lucide-check' })
	} catch (error) {
		showToast({ title: "Couldn't create the call", text: error.message, icon: 'lucide-x', iconClasses: 'text-ink-red-7' })
	} finally {
		creating.value = false
	}
}

async function connect() {
	connecting.value = true
	try {
		const { url } = await call('ob_projects.api.meetings.connect_my_calendar')
		window.location.href = url
	} catch (error) {
		connecting.value = false
		showToast({ title: "Couldn't connect", text: error.message, icon: 'lucide-x', iconClasses: 'text-ink-red-7' })
	}
}

async function copy() {
	await navigator.clipboard.writeText(props.block.meet_link)
	showToast({ title: 'Link copied', icon: 'lucide-check' })
}

function goToSettings() {
	open.value = false
	openSettings('google')
}
</script>
