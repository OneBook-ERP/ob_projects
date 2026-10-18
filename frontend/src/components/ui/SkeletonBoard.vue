<template>
	<div class="flex gap-3 overflow-hidden px-4 py-3 sm:px-6" aria-busy="true" aria-label="Loading board">
		<div v-for="column in 5" :key="column" class="flex w-72 shrink-0 xl:w-80 2xl:w-[22rem] flex-col gap-2 rounded-6 bg-surface-gray-1 p-2">
			<div class="mx-1 my-2 h-3 w-24 animate-pulse rounded-4 bg-surface-gray-3" />
			<div
				v-for="card in (column % 3) + 1"
				:key="card"
				class="flex animate-pulse flex-col gap-2 rounded-5 border border-outline-gray-1 bg-surface-base p-2.5"
			>
				<div class="h-2.5 w-20 rounded-4 bg-surface-gray-2" />
				<div class="h-3 w-4/5 rounded-4 bg-surface-gray-3" />
				<div class="h-2.5 w-1/2 rounded-4 bg-surface-gray-2" />
			</div>
		</div>
	</div>
</template>
