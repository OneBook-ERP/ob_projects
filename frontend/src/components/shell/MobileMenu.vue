<template>
	<BottomSheet v-model:open="open">
		<nav class="flex max-h-[75vh] flex-col gap-4 overflow-y-auto px-4 pb-[calc(1rem+env(safe-area-inset-bottom))]" aria-label="Menu">
			<div class="flex items-center gap-3">
				<Avatar :image="session.user_image || undefined" :label="session.full_name" size="xl" />
				<div class="min-w-0">
					<p class="truncate text-base-semibold text-ink-gray-9">{{ session.full_name }}</p>
					<p class="truncate text-sm text-ink-gray-5">{{ accountSubtitle }}</p>
				</div>
			</div>

			<section v-for="section in sections" :key="section.key" :aria-label="section.label">
				<h2 class="mb-1 text-xs-medium uppercase tracking-wide text-ink-gray-5">{{ section.label }}</h2>
				<template v-for="group in section.groups" :key="group.label || 'main'">
					<h3 v-if="group.label" class="mb-1 mt-2 text-xs text-ink-gray-5">{{ group.label }}</h3>
					<ul class="grid grid-cols-2 gap-1">
						<li v-for="item in group.items" :key="item.label">
							<button type="button" :class="[ROW, isRouteActive(route, item.route) && 'bg-surface-gray-3 text-ink-gray-9']" @click="go(item.route)">
								<Icon :icon="item.icon" class="size-4 shrink-0 text-ink-gray-6" />
								<span class="truncate">{{ item.label }}</span>
							</button>
						</li>
					</ul>
				</template>
			</section>

			<section v-if="apps.length" aria-label="Switch to">
				<h2 class="mb-1 text-xs-medium uppercase tracking-wide text-ink-gray-5">Switch to</h2>
				<ul class="grid grid-cols-2 gap-1">
					<li v-for="app in apps" :key="app.label">
						<button type="button" :class="ROW" @click="app.onClick">
							<component :is="app.slots.prefix" />
							<span class="truncate">{{ app.label }}</span>
						</button>
					</li>
				</ul>
			</section>

			<section aria-label="Account" class="flex flex-col gap-1 border-t border-outline-gray-1 pt-3">
				<button type="button" :class="ROW" @click="toggleTheme">
					<Icon :icon="theme === 'dark' ? 'lucide-sun' : 'lucide-moon'" class="size-4 text-ink-gray-6" />
					{{ theme === 'dark' ? 'Light mode' : 'Dark mode' }}
				</button>
				<button type="button" :class="ROW" @click="settings">
					<Icon icon="lucide-settings" class="size-4 text-ink-gray-6" />
					Settings
				</button>
				<button type="button" :class="[ROW, 'text-ink-red-7']" @click="logout">
					<Icon icon="lucide-log-out" class="size-4" />
					Log out
				</button>
			</section>
		</nav>
	</BottomSheet>
</template>

<script setup>
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Avatar, BottomSheet, Icon } from 'frappe-ui'
import { accountSubtitle, logout } from '@/composables/useAccount'
import { useNavSections } from '@/composables/useNavigation'
import { openSettings } from '@/composables/useSettings'
import { theme, toggleTheme } from '@/composables/useTheme'
import { isRouteActive } from '@/design/navigation'
import { appMenuOptions, useApps } from '@/stores/apps'
import { session } from '@/stores/session'

const open = defineModel('open', { type: Boolean, default: false })

const ROW = 'flex w-full min-w-0 items-center gap-2 rounded-5 px-2.5 py-2.5 text-left text-base text-ink-gray-8 active:bg-surface-gray-2'

const route = useRoute()
const router = useRouter()
const sections = useNavSections()
useApps()
const apps = computed(() => appMenuOptions())

function go(target) {
	open.value = false
	router.push(target)
}

function settings() {
	open.value = false
	openSettings()
}
</script>
