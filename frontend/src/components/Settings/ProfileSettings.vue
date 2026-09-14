<template>
	<div class="p-6">
		<div class="text-sm font-semibold text-ink-gray-9">{{ userEmail }}</div>
		<div class="mt-1 text-sm text-ink-gray-5">{{ roleLabel }}</div>
	</div>
</template>

<script setup>
// NOTE on data source (verified before writing this, do not change without
// re-verifying): this app's boot context does NOT set window.user or
// window.full_name.
//
// ob_projects/www/ob_projects.py builds context.boot from
// frappe.website.utils.get_boot_data(), which only returns:
// lang, apps_data, sysdefaults, time_zone, assets_json, sitename, is_fc_site
// (see apps/frappe/frappe/website/utils.py) — it adds csrf_token itself, but
// never a user/full_name key, flat or nested. That function is the
// lightweight *website* boot; it is not the desk boot (frappe.sessions.get)
// that desk/CRM-style apps get, which is where window.full_name-style globals
// normally come from.
//
// frappe.client.get_value / useDoc({doctype: 'User', ...}) were also
// considered and deliberately NOT used: this bench's live User doctype
// permissions grant `read` only to the System Manager role (Desk User only
// has `select`, verified via `bench execute frappe.permissions.get_valid_perms
// --kwargs "{'doctype': 'User'}"` on this site) — a plain internal or portal
// user would get a permission error trying to read even their own User doc
// through the generic doctype API, so it's not a safe source for a global
// "who am I" label in this app.
//
// frappe.auth.get_logged_user has no doctype permission check (it just
// returns frappe.session.user) and ob_projects.api.session.get_role is
// already used elsewhere in this app and known to work, so both are used
// here instead.
import { computed } from 'vue'
import { useCall } from 'frappe-ui'

const currentUser = useCall({
	url: '/api/v2/method/frappe.auth.get_logged_user',
	method: 'GET',
})

const role = useCall({
	url: '/api/v2/method/ob_projects.api.session.get_role',
	method: 'GET',
})

const userEmail = computed(() => {
	if (currentUser.data) return currentUser.data
	return currentUser.loading ? 'Loading…' : 'Unknown'
})

const roleLabel = computed(() => {
	if (!role.data) return ''
	if (role.data.is_internal) return 'Internal user'
	return role.data.customer ? `Customer: ${role.data.customer}` : 'Customer'
})
</script>
