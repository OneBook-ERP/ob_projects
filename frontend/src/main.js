import { createApp } from 'vue'
import { FrappeUI, useCall } from 'frappe-ui'
import App from './App.vue'
import { createAppRouter } from './router'
import './index.css'

async function bootstrap() {
	const roleCheck = useCall({
		url: '/api/v2/method/ob_projects.api.session.get_role',
		method: 'GET',
		immediate: false,
	})
	await roleCheck.fetch()
	if (roleCheck.error) {
		console.error(
			'ob_projects: failed to fetch role check, falling back to the client shell:',
			roleCheck.error,
		)
	}
	const isInternal = Boolean(roleCheck.data?.is_internal)

	const app = createApp(App)
	app.use(FrappeUI)
	app.use(createAppRouter(isInternal))
	app.mount('#app')
}

bootstrap()
