<template>
	<ul v-if="shots.length" class="mt-2 flex flex-wrap gap-2">
		<li v-for="shot in shots" :key="shot.name">
			<a :href="shot.file_url" target="_blank" rel="noopener" :title="`Open ${shot.file_name}`">
				<img
					:src="shot.file_url"
					:alt="shot.file_name"
					:class="['rounded-md border border-outline-gray-2 object-cover transition-transform hover:scale-[1.02]', size]"
				/>
			</a>
		</li>
	</ul>
</template>

<script setup>
defineProps({
	shots: { type: Array, default: () => [] },
	size: { type: String, default: 'size-24' },
})
</script>
