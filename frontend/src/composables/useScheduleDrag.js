import { ref } from 'vue'

// Shared between the backlog and the timeline: dataTransfer can't be read
// during dragover, so the dragged work lives here for the drag's duration.
// A backlog item arrives as `task` and a scheduled block as `block`; whichever
// one is here is what the drop acts on, so both keys always exist.
export const scheduleDrag = ref(null)

export function startScheduleDrag(event, { task = null, block = null, durationMin = 60, grabOffsetMin = 0, fromUser = null }) {
	scheduleDrag.value = { task, block, durationMin, grabOffsetMin, fromUser }
	event.dataTransfer.effectAllowed = 'move'
	event.dataTransfer.setData('text/plain', block?.name || task?.name || '')
}

export function endScheduleDrag() {
	scheduleDrag.value = null
}
