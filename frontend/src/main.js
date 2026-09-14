import { createApp } from 'vue'
import { FrappeUI } from 'frappe-ui'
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

async function bootstrap() {
	initTheme()
	const session = await loadSession()

	const app = createApp(App)
	app.use(FrappeUI)
	app.use(spritePlugin)
	app.use(createAppRouter(session.is_internal))
	app.mount('#app')

	connectRealtime()
}

bootstrap()
