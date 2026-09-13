import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import path from 'path'

export default defineConfig(async () => {
	const { default: frappeui } = await import('frappe-ui/vite')

	return {
		plugins: [
			frappeui({
				frontendRoute: '/ob-projects',
			}),
			vue(),
		],
		resolve: {
			alias: {
				'@': path.resolve(import.meta.dirname, 'src'),
			},
		},
	}
})
