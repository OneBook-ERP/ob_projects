<template>
	<Dialog v-model="open" :options="{ title: editing ? 'Edit pinned view' : 'Pin this view' }">
		<template #body-content>
			<form class="flex flex-col gap-4" @submit.prevent>
				<FormControl v-model="label" label="Name" placeholder="e.g. Faraday · open bugs" autofocus />
				<div class="flex flex-col gap-1.5">
					<span class="text-xs text-ink-gray-5">Icon</span>
					<div class="flex flex-wrap gap-1.5">
						<button
							v-for="name in ICONS"
							:key="name"
							type="button"
							:aria-label="name"
							:aria-pressed="icon === name"
							:class="[
								'rounded-md border p-2 transition-colors',
								icon === name ? 'border-outline-gray-4 bg-surface-gray-3' : 'border-outline-gray-2 hover:bg-surface-gray-2',
							]"
							@click="icon = name"
						>
							<Icon :icon="name" class="size-4 text-ink-gray-7" />
						</button>
					</div>
				</div>
				<label v-if="views.can_share" class="flex items-start gap-2 text-base text-ink-gray-8">
					<input v-model="isPublic" type="checkbox" class="mt-1" />
					<span>
						Share with the team
						<span class="block text-sm text-ink-gray-5">Shared pins show in everyone's sidebar.</span>
					</span>
				</label>
				<p class="text-sm text-ink-gray-5">{{ summary }}</p>
			</form>
		</template>
		<template #actions>
			<div class="flex items-center justify-end gap-2">
				<Button v-if="editing" variant="ghost" label="Remove pin" @click="remove" />
				<Button label="Cancel" @click="open = false" />
				<Button variant="solid" label="Save pin" :disabled="!label.trim()" :loading="saving" @click="submit" />
			</div>
		</template>
	</Dialog>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { Button, Dialog, FormControl } from 'frappe-ui'
import Icon from '@/components/Icon.vue'
import { showToast } from '@/utils/toast'
import { deleteView, saveView, useSavedViews } from '@/stores/views'

const ICONS = ['bookmark', 'star', 'funnel', 'flag', 'square-check', 'users', 'building-2', 'layers', 'circle-alert', 'calendar']

const props = defineProps({
	// The pin being edited, or null when pinning the page as it is now.
	view: { type: Object, default: null },
	route: { type: String, required: true },
	state: { type: Object, required: true },
})
const open = defineModel('open', { type: Boolean, default: false })

const views = useSavedViews()
const saving = ref(false)
// The dialog can be mounted with `open` already true (the sidebar's edit button),
// so the fields are filled here as well as whenever it reopens.
const label = ref(props.view?.label || '')
const icon = ref(props.view?.icon || 'bookmark')
const isPublic = ref(Boolean(props.view?.is_public))

const editing = computed(() => Boolean(props.view))
const summary = computed(() => {
	const state = editing.value ? props.view.state : props.state
	const count = Object.values(state.filters || {}).filter(Boolean).length
	return `${editing.value ? props.view.route : props.route} · ${count} ${count === 1 ? 'filter' : 'filters'}`
})

watch(open, (value) => {
	if (!value) return
	label.value = props.view?.label || ''
	icon.value = props.view?.icon || 'bookmark'
	isPublic.value = Boolean(props.view?.is_public)
})

async function submit() {
	saving.value = true
	try {
		await saveView({
			name: props.view?.name,
			label: label.value.trim(),
			route: props.view?.route || props.route,
			icon: icon.value,
			is_public: isPublic.value,
			state: editing.value ? props.view.state : props.state,
		})
		open.value = false
		showToast({ title: editing.value ? 'Pin updated' : 'Pinned to the sidebar', icon: 'check' })
	} catch (error) {
		showToast({ title: "Couldn't save the pin", text: error.message, icon: 'x', iconClasses: 'text-ink-red-4' })
	} finally {
		saving.value = false
	}
}

async function remove() {
	try {
		await deleteView(props.view.name)
		open.value = false
		showToast({ title: 'Pin removed', icon: 'check' })
	} catch (error) {
		showToast({ title: "Couldn't remove the pin", text: error.message, icon: 'x', iconClasses: 'text-ink-red-4' })
	}
}
</script>
