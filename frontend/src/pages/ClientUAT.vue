<template>
	<div class="p-6">
		<div v-if="!(queue.data || []).length" class="text-sm text-ink-gray-5">Nothing awaiting your approval.</div>
		<div
			v-for="entry in queue.data || []"
			:key="entry.name"
			class="mb-3 rounded border border-outline-gray-2 p-4"
		>
			<div class="text-sm font-medium text-ink-gray-9">{{ entry.subject }}</div>
			<div class="mt-2 flex gap-2">
				<Button label="Approve" theme="green" variant="subtle" @click="respond(entry.name, 'Approved')" />
				<Button label="Reject" theme="red" variant="subtle" @click="respond(entry.name, 'Rejected')" />
			</div>
		</div>
	</div>
</template>

<script setup>
import { watch } from 'vue'
import { Button, useCall } from 'frappe-ui'

const role = useCall({
	url: '/api/v2/method/ob_projects.api.session.get_role',
	method: 'GET',
	immediate: true,
})

const queue = useCall({
	url: '/api/v2/method/ob_projects.api.boards.get_uat_queue',
	method: 'GET',
	immediate: false,
})

watch(
	() => role.data?.customer,
	(customer) => {
		if (customer) queue.submit({ customer })
	}
)

function respond(name, decision) {
	const call = useCall({
		url: '/api/v2/method/ob_projects.api.uat.respond_to_uat',
		method: 'POST',
		params: { name, client_decision: decision },
		immediate: false,
		onSuccess: () => queue.submit({ customer: role.data.customer }),
	})
	call.fetch()
}
</script>
