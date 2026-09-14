import { ref } from 'vue'

// Shared between the backlog and the timeline: dataTransfer can't be read
// during dragover, so the dragged task lives here for the drag's duration.
export const scheduleDrag = ref(null)

export function startScheduleDrag(event, { task, durationMin = 60, grabOffsetMin = 0, fromUser = null }) {
	scheduleDrag.value = { task, durationMin, grabOffsetMin, fromUser }
	event.dataTransfer.effectAllowed = 'move'
	event.dataTransfer.setData('text/plain', task.name)
}

export function endScheduleDrag() {
	scheduleDrag.value = null
}
