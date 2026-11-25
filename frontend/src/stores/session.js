import { reactive } from 'vue'
import { get } from '../api'

export const session = reactive({
	user: null,
	full_name: '',
	user_image: null,
	is_internal: false,
	is_system_manager: false,
	can_manage: false,
	can_see_attendance: false,
	can_open_desk: false,
	customer: null,
	customer_name: null,
	customer_short_name: null,
})

export async function loadSession() {
	try {
		Object.assign(session, await get('ob_projects.api.session.get_session_user'))
	} catch (error) {
		console.error('ob_projects: could not load the session, falling back to the client shell:', error)
	}
	return session
}

export function isProjectOwner(task) {
	return session.is_system_manager || (task?.project_owner && task.project_owner === session.user)
}
