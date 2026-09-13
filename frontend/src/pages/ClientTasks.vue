<template>
	<div class="p-6">
		<div v-if="!(board.data || []).length" class="text-sm text-ink-gray-5">No tasks yet.</div>
		<TaskCard v-for="task in board.data || []" :key="task.name" :task="task" class="mb-2" />
	</div>
</template>

<script setup>
import { watch } from 'vue'
import { useCall } from 'frappe-ui'
import TaskCard from '../components/TaskCard.vue'

const role = useCall({
	url: '/api/v2/method/ob_projects.api.session.get_role',
	method: 'GET',
	immediate: true,
})

const board = useCall({
	url: '/api/v2/method/ob_projects.api.boards.get_client_board',
	method: 'GET',
	immediate: false,
})

watch(
	() => role.data?.customer,
	(customer) => {
		if (customer) board.submit({ customer })
	}
)
</script>
