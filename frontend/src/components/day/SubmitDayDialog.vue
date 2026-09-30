<template>
	<Dialog v-model="open" :options="{ title: `Submit ${formatDate(date, { weekday: 'long', day: 'numeric', month: 'long' })}`, size: '3xl' }">
		<template #body-content>
			<div class="flex flex-col gap-4">
				<p class="text-base text-ink-gray-6">
					These hours go to one timesheet for you, submitted. Corrections after that are made in Desk.
				</p>

				<table class="w-full text-base text-ink-gray-8">
					<thead>
						<tr class="border-b border-outline-gray-2 text-sm text-ink-gray-5">
							<th scope="col" class="py-1.5 text-left font-medium">Work</th>
							<th scope="col" class="py-1.5 text-left font-medium">Activity</th>
							<th scope="col" class="py-1.5 text-right font-medium">Time</th>
							<th scope="col" class="py-1.5 text-right font-medium">Hours</th>
						</tr>
					</thead>
					<tbody>
						<tr v-for="row in rows" :key="row.task || row.entry" class="border-b border-outline-gray-1">
							<td class="py-2 pr-3">
								<span class="block text-ink-gray-9">{{ row.title }}</span>
								<span class="text-sm text-ink-gray-5">
									{{ row.project_name || 'No task · your own time' }}
									<template v-if="row.completed"> · closed today</template>
									<template v-else-if="row.is_billable"> · billable</template>
								</span>
							</td>
							<td class="py-2 pr-3 text-ink-gray-7">{{ row.activity_type || '—' }}</td>
							<td class="py-2 pr-3 text-right tabular-nums text-ink-gray-7">{{ timeRange(row) }}</td>
							<td class="py-2 text-right tabular-nums text-ink-gray-7">{{ formatDuration(row.hours * 60) }}</td>
						</tr>
					</tbody>
					<tfoot>
						<tr class="font-medium text-ink-gray-9">
							<td class="py-2" colspan="3">{{ rows.length }} {{ rows.length === 1 ? 'entry' : 'entries' }}</td>
							<td class="py-2 text-right tabular-nums">{{ formatDuration(totalHours * 60) }}</td>
						</tr>
					</tfoot>
				</table>

				<FormControl v-model="note" type="textarea" label="Note (optional)" :rows="2" placeholder="Anything worth saying about the day" />
			</div>
		</template>
		<template #actions>
			<div class="flex items-center justify-end gap-2">
				<Button label="Cancel" @click="open = false" />
				<Button variant="solid" label="Submit the day" :disabled="!rows.length" :loading="saving" @click="submit" />
			</div>
		</template>
	</Dialog>
</template>

<script setup>
import { ref, watch } from 'vue'
import { Button, Dialog, FormControl } from 'frappe-ui'
import { call } from '@/api'
import { emitChange } from '@/realtime'
import { showToast } from '@/utils/toast'
import { formatDate, formatTime } from '@/design/dates'
import { formatDuration } from '@/design/schedule'

const props = defineProps({
	date: { type: String, required: true },
	rows: { type: Array, default: () => [] },
	totalHours: { type: Number, default: 0 },
})
const emit = defineEmits(['submitted'])
const open = defineModel('open', { type: Boolean, default: false })

const note = ref('')
const saving = ref(false)

watch(open, (isOpen) => {
	if (isOpen) note.value = ''
})

function timeRange(row) {
	return `${formatTime(row.from_time)}–${formatTime(row.to_time)}`
}

async function submit() {
	saving.value = true
	try {
		const day = await call('ob_projects.api.timesheets.submit_day', { date: props.date, note: note.value || null })
		emit('submitted', day)
		emitChange('day', props.date)
		open.value = false
		showToast({ title: `Day submitted · ${day.timesheet?.name}`, text: formatDuration(props.totalHours * 60), icon: 'check' })
	} catch (error) {
		showToast({ title: "Couldn't submit the day", text: error.message, icon: 'x', iconClasses: 'text-ink-red-4' })
	} finally {
		saving.value = false
	}
}
</script>
