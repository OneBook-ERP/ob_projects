import frappeUIPreset from 'frappe-ui/tailwind'

/** @type {import('tailwindcss').Config} */
export default {
	presets: [frappeUIPreset],
	theme: {
		// frappe-ui's preset sets screens through its plugin and stops at xl (1280px).
		// `extend` doesn't reach plugin-provided screens, so list them all, adding 2xl.
		screens: { sm: '640px', md: '768px', lg: '1024px', xl: '1280px', '2xl': '1536px' },
	},
	content: [
		'./index.html',
		'./src/**/*.{vue,js,ts,jsx,tsx}',
		'./node_modules/frappe-ui/src/**/*.{vue,js,ts}',
	],
}
