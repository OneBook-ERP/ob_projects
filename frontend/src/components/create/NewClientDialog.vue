<template>
	<Dialog v-model="state.open" :options="{ title: 'New client', size: 'lg' }">
		<template #body-content>
			<form class="flex flex-col gap-4" @submit.prevent>
				<div class="grid gap-4 sm:grid-cols-[1fr_9rem]">
					<FormControl v-model="form.customer_name" label="Company name" placeholder="Acme Industries Pvt Ltd" autofocus />
					<FormControl v-model="form.short_name" label="Short name" placeholder="ACME" />
				</div>
				<fieldset class="flex flex-col gap-4 rounded-md border border-outline-gray-2 p-3">
					<legend class="px-1 text-xs text-ink-gray-5">Client contact (optional)</legend>
					<div class="grid gap-4 sm:grid-cols-2">
						<FormControl v-model="form.contact_name" label="Name" placeholder="Priya Sharma" />
						<FormControl v-model="form.contact_email" type="email" label="Email" placeholder="priya@acme.com" />
					</div>
					<div>
						<Checkbox v-model="form.invite" label="Invite them to review work here" :disabled="!emailValid" />
						<p class="mt-1 pl-6 text-xs text-ink-gray-5">Sends a login invite. They'll only see this client's tasks and approvals.</p>
					</div>
				</fieldset>
			</form>
		</template>
		<template #actions="{ close }">
			<div class="flex justify-end gap-2">
				<Button label="Cancel" @click="close" />
				<Button variant="solid" label="Add client" :disabled="!valid" :loading="saving" @click="submit" />
			</div>
		</template>
	</Dialog>
</template>

<script setup>
import { computed, reactive, ref, watch } from 'vue'
import { showToast } from '@/utils/toast'
import { Button, Checkbox, Dialog, FormControl } from 'frappe-ui'
import { call } from '@/api'
import { createState } from '@/composables/useCreate'
import { reloadMeta } from '@/stores/meta'

const state = createState.client
const saving = ref(false)
const form = reactive({})

watch(
	() => state.open,
	(open) => {
		if (open) Object.assign(form, { customer_name: '', short_name: '', contact_name: '', contact_email: '', invite: false })
	},
)

const emailValid = computed(() => /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(form.contact_email || ''))
const valid = computed(() => form.customer_name?.trim() && (!form.contact_email || emailValid.value))

async function submit() {
	if (!valid.value || saving.value) return
	saving.value = true
	try {
		const client = await call('ob_projects.api.projects.create_client', {
			...form,
			invite: form.invite && emailValid.value,
		})
		await reloadMeta()
		state.open = false
		const access = client.access
		showToast({
			title: 'Client added',
			text: !access?.user
				? client.customer_name
				: access.email_sent
					? `Invite emailed to ${access.user}`
					: `Login ready for ${access.user}. Email isn't set up, so share a set-password link from Client access.`,
			icon: 'check',
		})
	} catch (error) {
		showToast({ title: "Couldn't add the client", text: error.message, icon: 'x', iconClasses: 'text-ink-red-4' })
	} finally {
		saving.value = false
	}
}
</script>
