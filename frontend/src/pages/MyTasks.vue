<template>
	<div class="flex gap-4 overflow-x-auto p-6">
		<KanbanColumn v-for="group in groups" :key="group.title" :title="group.title" :tasks="group.tasks" @moved="board.fetch()" />
	</div>
</template>

<script setup>
import { computed } from 'vue'
import { useCall } from 'frappe-ui'
import KanbanColumn from '../components/KanbanColumn.vue'
import { groupTasksByStatus } from '../utils/kanban'

const board = useCall({
	url: '/api/v2/method/ob_projects.api.boards.get_resource_board',
	method: 'GET',
	immediate: true,
})

const groups = computed(() => groupTasksByStatus(board.data || []))
</script>
