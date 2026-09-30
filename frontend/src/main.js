import { createApp } from 'vue'
import { FrappeUI } from 'frappe-ui'
import posthog from 'posthog-js'
// Injects the lucide SVG sprite into the DOM (as a hidden <div id="lucide-sprite">
// prepended to <body>) so Icon.vue's <use href="#..."> references resolve.
// Without this, <use> tags compile and render fine but produce no visible icon.
import { spritePlugin } from 'frappe-ui/icons'
import App from './App.vue'
import { createAppRouter } from './router'
import { loadSession } from './stores/session'
import { connectRealtime } from './realtime'
import { initTheme } from './composables/useTheme'
import './index.css'

function initAnalytics(session) {
	// window.posthog_api_key/posthog_host come from the boot context (see
	// ob_projects/www/ob_projects.py); they're site-config-backed, never
	// committed to the repo, and absent (undefined) on sites that haven't
	// set them up — in that case posthog-js is loaded but never init'd.
	if (!window.posthog_api_key) return

	posthog.init(window.posthog_api_key, {
		api_host: window.posthog_host || 'https://us.i.posthog.com',
		person_profiles: 'identified_only',
	})
	if (session.user) {
		posthog.identify(session.user, { email: session.user, name: session.full_name })
	}
}

async function bootstrap() {
	initTheme()
	const session = await loadSession()
	initAnalytics(session)

	const app = createApp(App)
	app.use(FrappeUI)
	app.use(spritePlugin)
	app.use(createAppRouter(session.is_internal))
	app.mount('#app')

	connectRealtime()
}

bootstrap()
