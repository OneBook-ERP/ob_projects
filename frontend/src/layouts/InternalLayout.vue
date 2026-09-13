<template>
	<div class="flex h-screen">
		<aside class="w-56 shrink-0 border-r border-gray-200 p-4">
			<div class="mb-6 text-lg font-semibold">OB Projects</div>
			<nav class="flex flex-col gap-1">
				<router-link to="/" class="rounded px-2 py-1 hover:bg-gray-100">Home</router-link>
				<router-link to="/my-day" class="rounded px-2 py-1 hover:bg-gray-100">My Day</router-link>
				<router-link to="/my-tasks" class="rounded px-2 py-1 hover:bg-gray-100">My Tasks</router-link>
				<router-link to="/clients" class="rounded px-2 py-1 hover:bg-gray-100">Clients</router-link>
				<router-link to="/owner-queue" class="rounded px-2 py-1 hover:bg-gray-100">Owner Queue</router-link>
				<router-link to="/pipeline" class="rounded px-2 py-1 hover:bg-gray-100">Pipeline</router-link>
				<router-link to="/standup" class="rounded px-2 py-1 hover:bg-gray-100">Standup</router-link>
			</nav>
		</aside>
		<main class="flex-1 overflow-auto">
			<router-view />
		</main>
	</div>
</template>
