import { call, callForTask } from '@/api'
import { formatDate, formatTime, todayISO } from '@/design/dates'
import { emitChange } from '@/realtime'
import { showToast } from '@/utils/toast'

// Start work moves the task on, puts the person on it and books it into their
// day. The toast says where it landed, with an Undo for the booking only.
export async function startWork(taskName) {
	const { status, block } = await callForTask(taskName, 'ob_projects.api.lifecycle.start_work', { task_name: taskName })
	emitChange('task', taskName)
	if (block) {
		const day = String(block.from_time).slice(0, 10) === todayISO() ? 'Today' : formatDate(block.from_time, { weekday: 'short', day: 'numeric', month: 'short' })
		showToast({
			title: 'Started — booked into your day',
			text: `${day}, ${formatTime(block.from_time)}–${formatTime(block.to_time)}`,
			icon: 'lucide-check',
			action: {
				label: 'Undo',
				onClick: async () => {
					try {
						await call('ob_projects.api.blocks.delete_block', { name: block.name })
						emitChange('task', taskName)
					} catch (error) {
						showToast({ title: "Couldn't remove the booking", text: error.message, icon: 'lucide-x' })
					}
				},
			},
		})
	} else {
		showToast({ title: `Moved to ${status}`, text: 'Already in your day, or no free stretch in the next two weeks.', icon: 'lucide-check' })
	}
	return status
}
