<template>
	<div class="flex h-screen flex-col">
		<header class="flex items-center gap-4 border-b border-outline-gray-2 p-4">
			<div class="font-semibold text-ink-gray-9">OB Projects</div>
			<nav class="flex gap-2">
				<Button
					v-for="item in navItems"
					:key="item.route"
					:label="item.label"
					:route="item.route"
					variant="ghost"
					theme="gray"
				>
					<template #prefix>
						<Icon :icon="item.icon" class="h-4" />
					</template>
				</Button>
			</nav>
		</header>
		<main class="flex-1 overflow-auto">
			<router-view />
		</main>
	</div>
</template>

<script setup>
import { Button } from 'frappe-ui'
import Icon from '@/components/Icon.vue'

// Icon ids are lucide sprite ids, not feather names (see InternalLayout.vue
// for why 'check-square' became 'square-check').
const navItems = [
	{ label: 'My Tasks', icon: 'square-check', route: '/' },
	{ label: 'UAT Approvals', icon: 'clipboard', route: '/uat' },
]
</script>
