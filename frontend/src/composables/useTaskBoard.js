import { useQuery } from './useQuery'
import { onChange } from '../realtime'

/** A task list that refetches on any task change and can be patched optimistically. */
export function useTaskBoard(method, params, options) {
	const board = useQuery(method, params, options)
	onChange('task', () => board.reload())

	board.patchTask = (name, patch) => {
		board.setData((rows) => (rows || []).map((row) => (row.name === name ? { ...row, ...patch } : row)))
	}
	return board
}
