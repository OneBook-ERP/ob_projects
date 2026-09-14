<template>
	<div class="p-6">
		<select
			v-model="selectedCustomer"
			class="mb-4 rounded border border-outline-gray-2 p-2 text-sm"
			@change="board.submit({ customer: selectedCustomer })"
		>
			<option value="" disabled>Select a customer</option>
			<option v-for="customer in customers.data || []" :key="customer.name" :value="customer.name">
				{{ customer.customer_name }}
			</option>
		</select>
		<div v-if="selectedCustomer" class="flex gap-4 overflow-x-auto">
			<KanbanColumn v-for="group in groups" :key="group.title" :title="group.title" :tasks="group.tasks" @moved="board.submit({ customer: selectedCustomer })" />
		</div>
	</div>
</template>

<script setup>
import { ref, computed } from 'vue'
import { useList } from 'frappe-ui'
import { useCall } from 'frappe-ui'
import KanbanColumn from '../components/KanbanColumn.vue'
import { groupTasksByStatus } from '../utils/kanban'

const selectedCustomer = ref('')

const customers = useList({
	doctype: 'Customer',
	fields: ['name', 'customer_name'],
})

const board = useCall({
	url: '/api/v2/method/ob_projects.api.boards.get_client_board',
	method: 'GET',
	immediate: false,
})

const groups = computed(() => groupTasksByStatus(board.data || []))
</script>
