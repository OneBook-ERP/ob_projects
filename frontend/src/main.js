import { createApp } from 'vue'
import { FrappeUI, useCall } from 'frappe-ui'
// Injects the lucide SVG sprite into the DOM (as a hidden <div id="lucide-sprite">
// prepended to <body>) so Icon.vue's <use href="#..."> references resolve.
// Without this, <use> tags compile and render fine but produce no visible icon.
import { spritePlugin } from 'frappe-ui/icons'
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
	app.use(spritePlugin)
	app.use(createAppRouter(isInternal))
	app.mount('#app')
}

bootstrap()
