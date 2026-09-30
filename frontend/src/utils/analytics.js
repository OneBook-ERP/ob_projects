import posthog from 'posthog-js'

// No-op when PostHog was never initialised (window.posthog_api_key unset —
// see main.js) so every call site can fire unconditionally.
export function track(event, properties = {}) {
	if (!window.posthog_api_key) return
	posthog.capture(event, properties)
}
