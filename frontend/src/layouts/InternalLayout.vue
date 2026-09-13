<template>
	<div class="flex h-screen">
		<aside class="flex w-56 shrink-0 flex-col justify-between border-r border-outline-gray-2 p-4">
			<div>
				<div class="mb-6 text-lg font-semibold text-ink-gray-9">OB Projects</div>
				<nav class="flex flex-col gap-1">
					<Button
						v-for="item in navItems"
						:key="item.route"
						:label="item.label"
						:iconLeft="item.icon"
						:route="item.route"
						variant="ghost"
						theme="gray"
						class="w-full !justify-start"
					/>
				</nav>
			</div>
			<Avatar label="U" size="md" />
		</aside>
		<main class="flex-1 overflow-auto">
			<router-view />
		</main>
	</div>
</template>

<script setup>
import { Button, Avatar } from 'frappe-ui'

const navItems = [
	{ label: 'Home', icon: 'home', route: '/' },
	{ label: 'My Day', icon: 'calendar', route: '/my-day' },
	{ label: 'My Tasks', icon: 'check-square', route: '/my-tasks' },
	{ label: 'Clients', icon: 'users', route: '/clients' },
	{ label: 'Owner Queue', icon: 'check-circle', route: '/owner-queue' },
	{ label: 'Pipeline', icon: 'trending-up', route: '/pipeline' },
	{ label: 'Standup', icon: 'activity', route: '/standup' },
]
</script>
