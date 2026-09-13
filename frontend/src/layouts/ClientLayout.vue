<template>
	<div class="flex h-screen flex-col">
		<header class="flex items-center gap-4 border-b border-outline-gray-2 p-4">
			<div class="font-semibold text-ink-gray-9">OB Projects</div>
			<nav class="flex gap-2">
				<Button
					v-for="item in navItems"
					:key="item.route"
					:label="item.label"
					:iconLeft="item.icon"
					:route="item.route"
					variant="ghost"
					theme="gray"
				/>
			</nav>
		</header>
		<main class="flex-1 overflow-auto">
			<router-view />
		</main>
	</div>
</template>

<script setup>
import { Button } from 'frappe-ui'

const navItems = [
	{ label: 'My Tasks', icon: 'check-square', route: '/' },
	{ label: 'UAT Approvals', icon: 'clipboard', route: '/uat' },
]
</script>
