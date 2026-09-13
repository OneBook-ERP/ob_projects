<template>
	<div class="flex h-screen flex-col">
		<header class="flex items-center gap-4 border-b border-gray-200 p-4">
			<div class="font-semibold">OB Projects</div>
			<nav class="flex gap-4">
				<router-link to="/" class="hover:underline">My Tasks</router-link>
				<router-link to="/uat" class="hover:underline">UAT Approvals</router-link>
			</nav>
		</header>
		<main class="flex-1 overflow-auto">
			<router-view />
		</main>
	</div>
</template>
