// Excel downloads are plain GETs: the browser saves what the server sends.
const BASE = '/api/method/ob_projects.api.task_sheet'

function download(method, params) {
	const query = new URLSearchParams(params)
	window.location.href = `${BASE}.${method}?${query}`
}

export function exportTasks(project, filters) {
	download('export_tasks', { project, filters: JSON.stringify(filters || {}) })
}

export function downloadTemplate(project) {
	download('download_template', { project })
}
