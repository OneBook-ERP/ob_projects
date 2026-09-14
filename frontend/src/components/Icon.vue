<template>
	<!-- Renders from the lucide sprite injected into the DOM by frappe-ui's
	     spritePlugin (see src/main.js). Lucide is not a strict superset of
	     feather naming: some icon ids were renamed on the lucide fork (e.g.
	     feather's `home` -> lucide's `house`, `check-square` -> `square-check`),
	     so callers must pass the sprite's actual id, not the old feather name. -->
	<svg
		v-if="typeof icon === 'string'"
		viewBox="0 0 24 24"
		fill="none"
		stroke="currentColor"
		stroke-width="1.5"
		stroke-linecap="round"
		stroke-linejoin="round"
		class="shrink-0"
		v-bind="$attrs"
	>
		<use :href="`#${icon.replace(/^lucide-/, '')}`" />
	</svg>
	<component :is="icon" v-else v-bind="$attrs" />
</template>

<script setup>
defineProps({ icon: { type: [String, Object, Function], required: true } })
</script>
