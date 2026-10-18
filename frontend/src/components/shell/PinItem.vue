<template>
	<SidebarItem
		class="group"
		:label="view.label"
		:icon="storedIcon(view.icon, 'lucide-bookmark')"
		:route="{ path: view.route, query: { ...(view.state.query || {}), view: view.name } }"
		:active="route.query.view === view.name"
	>
		<template v-if="view.is_mine || views.can_share" #suffix>
			<button
				type="button"
				class="rounded-4 p-1 text-ink-gray-5 opacity-0 transition-opacity hover:bg-surface-gray-3 hover:text-ink-gray-8 focus-visible:opacity-100 group-hover:opacity-100"
				:aria-label="`Edit pin ${view.label}`"
				@click="$emit('edit', view)"
			>
				<Icon icon="lucide-ellipsis" class="size-4" />
			</button>
		</template>
	</SidebarItem>
</template>

<script setup>
import { useRoute } from 'vue-router'
import { Icon, SidebarItem } from 'frappe-ui'
import { storedIcon } from '@/design/icons'
import { useSavedViews } from '@/stores/views'

defineProps({ view: { type: Object, required: true } })
defineEmits(['edit'])

const route = useRoute()
const views = useSavedViews()
</script>
