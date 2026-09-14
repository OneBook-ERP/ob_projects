<template>
	<Dropdown :options="options" side="top" align="start">
		<template #default="{ open }">
			<button
				type="button"
				:class="[
					'flex w-full min-w-0 items-center gap-2 rounded-md p-1.5 text-left transition-colors hover:bg-surface-gray-3 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3',
					open && 'bg-surface-gray-3',
				]"
				:aria-label="`Account menu for ${session.full_name}`"
			>
				<Avatar :image="session.user_image || undefined" :label="session.full_name" size="md" />
				<span v-if="!collapsed" class="min-w-0 flex-1">
					<span class="block truncate text-sm font-medium text-ink-gray-8">{{ session.full_name }}</span>
					<span class="block truncate text-xs text-ink-gray-5">{{ subtitle }}</span>
				</span>
			</button>
		</template>
	</Dropdown>
</template>

<script setup>
import { computed } from 'vue'
import { useRouter } from 'vue-router'
import { Avatar, Dropdown } from 'frappe-ui'
import { session } from '@/stores/session'
import { theme, toggleTheme } from '@/composables/useTheme'

defineProps({ collapsed: { type: Boolean, default: false } })
const router = useRouter()

const subtitle = computed(() =>
	session.is_internal ? session.user : session.customer_short_name || session.customer_name || session.user,
)

const options = computed(() => [
	{
		label: theme.value === 'dark' ? 'Light mode' : 'Dark mode',
		icon: theme.value === 'dark' ? 'sun' : 'moon',
		onClick: toggleTheme,
	},
	...(session.is_internal ? [{ label: 'Settings', icon: 'settings', onClick: () => router.push('/settings') }] : []),
	{ label: 'Log out', icon: 'log-out', onClick: logout },
])

async function logout() {
	// logout is a v1-only special route in Frappe's request handler.
	await fetch('/api/method/logout', {
		method: 'POST',
		credentials: 'same-origin',
		headers: { 'X-Frappe-CSRF-Token': window.csrf_token },
	}).catch(() => null)
	window.location.href = '/login'
}
</script>
