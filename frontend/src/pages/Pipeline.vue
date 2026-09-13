<template>
	<div class="p-6">
		<div v-for="(projects, stage) in pipeline.data || {}" :key="stage" class="mb-4">
			<div class="mb-2 text-sm font-semibold text-ink-gray-7">{{ stage }} ({{ projects.length }})</div>
			<div class="flex flex-col gap-2">
				<div
					v-for="project in projects"
					:key="project.name"
					class="rounded border border-outline-gray-2 p-3 text-sm text-ink-gray-9"
				>
					{{ project.project_name }}
				</div>
			</div>
		</div>
	</div>
</template>

<script setup>
import { useCall } from 'frappe-ui'

const pipeline = useCall({
	url: '/api/v2/method/ob_projects.api.boards.get_delivery_pipeline',
	method: 'GET',
	immediate: true,
})
</script>
