<template>
	<Teleport to="body">
		<Transition enter-active-class="transition-opacity duration-150" enter-from-class="opacity-0" leave-active-class="transition-opacity duration-150" leave-to-class="opacity-0">
			<div v-if="open" class="fixed inset-0 z-30 bg-black/20" aria-hidden="true" @click="open = false" />
		</Transition>
		<Transition
			enter-active-class="motion-safe:transition-transform motion-safe:duration-200 ease-out"
			enter-from-class="-translate-x-full"
			leave-active-class="motion-safe:transition-transform motion-safe:duration-150 ease-in"
			leave-to-class="-translate-x-full"
		>
			<aside
				v-if="open"
				ref="panelRef"
				role="dialog"
				aria-modal="true"
				aria-labelledby="notifications-heading"
				tabindex="-1"
				:class="[
					'fixed inset-y-0 left-0 z-40 flex w-full flex-col bg-surface-base shadow-2xl focus:outline-none sm:w-[26rem] 2xl:w-[30rem]',
					besideRail && 'sm:left-[50px]',
				]"
				@keydown.esc="!isPopupOpen() && (open = false)"
			>
				<header class="flex flex-col gap-3 border-b border-outline-gray-2 px-4 py-3">
					<div class="flex items-center gap-2">
						<h2 id="notifications-heading" class="text-base-semibold text-ink-gray-9">Notifications</h2>
						<span v-if="inbox.unread" class="rounded-full bg-surface-red-2 px-1.5 text-sm-semibold tabular-nums text-ink-red-7">{{ inbox.unread }} unread</span>
						<Button class="ml-auto" variant="ghost" icon-left="lucide-check-check" label="Mark all read" :disabled="!inbox.unread" @click="markAllRead" />
						<Button variant="ghost" icon="lucide-x" label="Close notifications" @click="open = false" />
					</div>
					<TabButtons v-model="filter" :options="[{ label: 'All', value: 'all' }, { label: `Unread${inbox.unread ? ` · ${inbox.unread}` : ''}`, value: 'unread' }]" />
				</header>

				<div class="min-h-0 flex-1 overflow-y-auto">
					<ErrorState v-if="inbox.error && !inbox.loaded" :error="inbox.error" title="Notifications didn't load" @retry="loadInbox" />
					<SkeletonList v-else-if="!inbox.loaded" :rows="5" />
					<EmptyState
						v-else-if="!visible.length"
						icon="lucide-bell"
						:title="filter === 'unread' ? 'No unread notifications' : 'You\'re all caught up'"
						message="Reviews, send-backs, client decisions and comments on your work show up here."
					/>
					<section v-for="group in groups" v-else :key="group.label" :aria-label="group.label">
						<h3 class="sticky top-0 z-10 bg-surface-base px-4 pb-1 pt-3 text-sm-medium text-ink-gray-5">{{ group.label }}</h3>
						<ul>
							<li v-for="item in group.items" :key="item.name">
								<button
									type="button"
									:class="['flex w-full items-start gap-3 px-4 py-3 text-left transition-colors hover:bg-surface-gray-1 focus-visible:bg-surface-gray-2 focus-visible:outline-none', !item.read && 'bg-surface-gray-1']"
									@click="openItem(item)"
								>
									<UserAvatar v-if="item.from_user" :person="item.from_user" size="md" />
									<span v-else class="grid size-8 shrink-0 place-items-center rounded-full bg-surface-gray-2 text-ink-gray-5">
										<Icon icon="lucide-bell" class="size-4" />
									</span>
									<span class="min-w-0 flex-1">
										<span :class="['line-clamp-3 text-base', item.read ? 'text-ink-gray-6' : 'font-medium text-ink-gray-9']">{{ item.text }}</span>
										<span v-if="item.detail" class="mt-0.5 line-clamp-2 block text-sm text-ink-gray-6">{{ item.detail }}</span>
										<time :datetime="item.creation" :title="formatDateTime(item.creation)" class="mt-0.5 block text-sm text-ink-gray-5">{{ timeAgo(item.creation) }}</time>
									</span>
									<span v-if="!item.read" class="mt-1.5 size-2 shrink-0 rounded-full bg-blue-500" aria-label="Unread" />
								</button>
							</li>
						</ul>
					</section>
				</div>
			</aside>
		</Transition>
	</Teleport>
</template>

<script setup>
import { computed, nextTick, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { Button, Icon, TabButtons } from 'frappe-ui'
import EmptyState from '@/components/ui/EmptyState.vue'
import ErrorState from '@/components/ui/ErrorState.vue'
import SkeletonList from '@/components/ui/SkeletonList.vue'
import UserAvatar from '@/components/ui/UserAvatar.vue'
import { useTaskDrawer } from '@/composables/useTaskDrawer'
import { dayDiff, formatDateTime, timeAgo } from '@/design/dates'
import { inbox, loadInbox, markAllRead, markRead } from '@/stores/notifications'
import { session } from '@/stores/session'

const open = defineModel('open', { type: Boolean, default: false })
// Opens next to the app rail rather than over it, so the bell that opened it stays in view.
defineProps({ besideRail: { type: Boolean, default: false } })

// Escape belongs to an open picker or menu first; only a free Escape closes the panel.
function isPopupOpen() {
	return Boolean(document.querySelector('[data-reka-popper-content-wrapper]'))
}


const router = useRouter()
const { openTask } = useTaskDrawer()
const panelRef = ref(null)
const filter = ref('all')

watch(open, async (isOpen) => {
	if (!isOpen) return
	loadInbox()
	await nextTick()
	panelRef.value?.focus()
})

const visible = computed(() => inbox.items.filter((item) => filter.value === 'all' || !item.read))

const groups = computed(() => {
	const buckets = [
		{ label: 'Today', items: [] },
		{ label: 'Yesterday', items: [] },
		{ label: 'Earlier', items: [] },
	]
	for (const item of visible.value) {
		const diff = dayDiff(item.creation)
		buckets[diff === 0 ? 0 : diff === -1 ? 1 : 2].items.push(item)
	}
	return buckets.filter((bucket) => bucket.items.length)
})

function openItem(item) {
	markRead([item.name])
	open.value = false
	if (item.task) {
		openTask(item.task)
	} else if (item.url?.startsWith('/ob-projects')) {
		router.push(item.url.replace(/^\/ob-projects/, '') || '/')
	} else if (item.url && session.is_internal) {
		window.open(item.url, '_blank', 'noopener')
	}
}
</script>
