<template>
	<svg :viewBox="`0 0 ${WIDTH} ${HEIGHT}`" class="h-9 w-[140px] overflow-visible" role="img" :aria-label="label">
		<path :d="areaPath" fill="currentColor" opacity="0.14" />
		<path :d="linePath" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linejoin="round" />
		<circle v-if="points.length" :cx="last.x" :cy="last.y" r="2.5" fill="currentColor" />
	</svg>
</template>

<script setup>
import { computed } from 'vue'

const WIDTH = 140
const HEIGHT = 36
const PAD = 3

const props = defineProps({
	values: { type: Array, default: () => [] },
	label: { type: String, default: '' },
})

const points = computed(() => {
	const values = props.values
	if (!values.length) return []
	const max = Math.max(1, ...values)
	const step = values.length > 1 ? (WIDTH - PAD * 2) / (values.length - 1) : 0
	return values.map((value, index) => ({
		x: PAD + index * step,
		y: HEIGHT - PAD - (value / max) * (HEIGHT - PAD * 2),
	}))
})

const last = computed(() => points.value[points.value.length - 1])
const linePath = computed(() => points.value.map((p, i) => `${i ? 'L' : 'M'}${p.x},${p.y}`).join(' '))
const areaPath = computed(() => {
	if (!points.value.length) return ''
	return `${linePath.value} L${last.value.x},${HEIGHT - PAD} L${points.value[0].x},${HEIGHT - PAD} Z`
})
</script>
