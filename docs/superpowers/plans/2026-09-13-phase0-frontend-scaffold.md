# OB Projects — Phase 0: Frontend Scaffold Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Stand up the Vue 3 + frappe-ui + Vite skeleton for the `ob_projects` frontend — build tooling, routing, and both role-based shells (internal sidebar app, client minimal portal) rendering empty placeholder pages for all 9 screens. No real board/task data wiring yet — that's a follow-up plan once the backend read APIs (separate Phase 1 plan) exist and this scaffold is in place.

**Architecture:** Standard Vite + Vue 3 SPA in `ob_projects/frontend/`, served at its own route via Frappe's `website_route_rules`, per this repo's `frappe-app-dev` skill (`frontend-vue.md`). A single tiny whitelisted Python endpoint resolves whether the logged-in user is internal (has an Employee record) or a client (Website User), and the frontend boots one of two route trees/layouts accordingly — matching the approved UI design spec's role-based nav model.

**Tech Stack:** Vue 3, Vite, `frappe-ui`, `vue-router` 4, Tailwind CSS. No new test framework — verification is build success + structural checks in this plan, with a final manual browser check by the controller before this plan is considered done (per this project's convention of testing UI changes live before calling them complete).

**Spec:** `docs/superpowers/specs/2026-09-13-ob-projects-ui-design.md` (sections 2, 3, 5, 6 — app shells, nav, screen inventory).

## Global Constraints

- Frappe bench: `project-bench`. App: `ob_projects` at `/workspace/development/project-bench/apps/ob_projects`. Branch: `phase1-data-model` (shared with the concurrent backend Phase 1 plan — this plan's files, `frontend/` and `ob_projects/api/session.py`, don't overlap that plan's files, so both can commit to the same branch safely; never run `git checkout` on this repo while another plan's implementer may be mid-task).
- `ob_projects/api/__init__.py` may already exist (created by the backend plan's Task 6). Create it only if it's missing — never overwrite it.
- SPA route prefix: exactly `/ob-projects` (matches the app name, matches the spec).
- The 9 screens and their route paths (exact names, from the spec's screen inventory — Section 6 below has the full mapping) are the complete scope of this plan. Do not add screens, do not wire real data — every page is a placeholder.
- No new test framework (no Vitest/Jest). Verification per task is: `yarn build` exits 0, plus the structural check the task specifies. A live browser check happens once, by the controller, after both tasks are reviewed clean — not per-task, and not by the implementer.
- Follow `frontend-vue.md`'s `vite.config.ts` and `website_route_rules` pattern verbatim — don't invent a different build/routing wiring mechanism.

---

### Task 1: Vite/Vue3/frappe-ui/Tailwind scaffold + bench route wiring

**Files:**
- Create: `ob_projects/frontend/` (via `yarn create vite`) — `src/main.js`, `src/App.vue`, `index.html`, `package.json`, etc.
- Modify: `ob_projects/frontend/vite.config.ts`
- Create: `ob_projects/frontend/tailwind.config.js`, `ob_projects/frontend/postcss.config.js`
- Modify: `ob_projects/frontend/src/main.js`
- Create: `ob_projects/frontend/src/index.css`
- Modify: `ob_projects/hooks.py` (add `website_route_rules`)

**Interfaces:**
- Produces: a working Vite build pipeline at `ob_projects/frontend/`, output directory configured so `bench build --app ob_projects` (or `yarn build` run manually) places built assets where Frappe's website route can serve them, per the `frappeui()` vite plugin's own conventions. `frontendRoute: '/ob-projects'` is the single source of truth for the SPA's route prefix — Task 2 consumes this same prefix in `vue-router`'s `createWebHistory('/ob-projects')`.

- [ ] **Step 1: Scaffold the Vite + Vue project**

```bash
cd /workspace/development/project-bench/apps/ob_projects
yarn create vite frontend --template vue
```

- [ ] **Step 2: Add dependencies**

```bash
cd /workspace/development/project-bench/apps/ob_projects/frontend
yarn add vue-router frappe-ui
yarn add -D tailwindcss postcss autoprefixer
npx tailwindcss init -p
```

- [ ] **Step 3: Configure Tailwind content paths**

Edit `ob_projects/frontend/tailwind.config.js`:

```javascript
/** @type {import('tailwindcss').Config} */
export default {
	content: ['./index.html', './src/**/*.{vue,js,ts,jsx,tsx}'],
	theme: {
		extend: {},
	},
	plugins: [],
}
```

- [ ] **Step 4: Add Tailwind directives**

Create `ob_projects/frontend/src/index.css`:

```css
@tailwind base;
@tailwind components;
@tailwind utilities;
```

Edit `ob_projects/frontend/src/main.js` to import it (this file is rewritten fully in Task 2 once the router exists — for this task, just get the import in and confirm the build picks it up):

```javascript
import { createApp } from 'vue'
import App from './App.vue'
import './index.css'

createApp(App).mount('#app')
```

- [ ] **Step 5: Write the frappe-ui-aware `vite.config.ts`**

```typescript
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
				'@': path.resolve(__dirname, 'src'),
			},
		},
	}
})
```

Delete the default `vite.config.js` that `yarn create vite` generated if this new `vite.config.ts` leaves both present (Vite will otherwise pick whichever it finds first, which is ambiguous) — keep only `vite.config.ts`.

- [ ] **Step 6: Wire the bench route**

Edit `ob_projects/hooks.py`, replacing the commented-out `website_route_rules` block:

```python
# automatically create page for each record of this doctype
# website_generators = ["Web Page"]
```

Add above it (or anywhere at module level in `hooks.py`):

```python
website_route_rules = [
	{"from_route": "/ob-projects/<path:app_path>", "to_route": "ob-projects"},
	{"from_route": "/ob-projects", "to_route": "ob-projects"},
]
```

- [ ] **Step 7: Verify the build**

```bash
cd /workspace/development/project-bench/apps/ob_projects/frontend
yarn build
```

Expected: exits 0, no errors. Note whatever output directory it prints (the `frappeui()` plugin sets this based on `frontendRoute` — do not hand-edit `outDir`, trust the plugin's default).

- [ ] **Step 8: Commit**

```bash
cd /workspace/development/project-bench/apps/ob_projects
git add frontend/ hooks.py
git commit -m "feat: scaffold Vue3 + frappe-ui + Vite frontend"
```

---

### Task 2: Router, role-based shells, and placeholder pages for all 9 screens

**Files:**
- Create: `ob_projects/api/session.py`
- Create: `ob_projects/api/__init__.py` (only if it doesn't already exist — check first, don't overwrite)
- Create: `ob_projects/frontend/src/router.js`
- Create: `ob_projects/frontend/src/layouts/InternalLayout.vue`
- Create: `ob_projects/frontend/src/layouts/ClientLayout.vue`
- Create: `ob_projects/frontend/src/pages/Home.vue`
- Create: `ob_projects/frontend/src/pages/MyDay.vue`
- Create: `ob_projects/frontend/src/pages/MyTasks.vue`
- Create: `ob_projects/frontend/src/pages/Clients.vue`
- Create: `ob_projects/frontend/src/pages/OwnerQueue.vue`
- Create: `ob_projects/frontend/src/pages/Pipeline.vue`
- Create: `ob_projects/frontend/src/pages/Standup.vue`
- Create: `ob_projects/frontend/src/pages/ClientTasks.vue`
- Create: `ob_projects/frontend/src/pages/ClientUAT.vue`
- Modify: `ob_projects/frontend/src/App.vue`
- Modify: `ob_projects/frontend/src/main.js`

**Interfaces:**
- Consumes: `frontendRoute: '/ob-projects'` from Task 1's `vite.config.ts` (used as the `createWebHistory` base here — must match exactly).
- Produces: `ob_projects.api.session.get_role() -> {"is_internal": bool}`, whitelisted, called once at boot by `main.js` before the app mounts. `router.js` exports `createAppRouter(isInternal: boolean)`.
- Screen-to-file mapping (exact, from the spec's screen inventory — this is the complete list, do not add or drop any):

| Spec screen name | Shell | File | Route path |
|---|---|---|---|
| Home | Internal | `pages/Home.vue` | `/` |
| My Day | Internal | `pages/MyDay.vue` | `/my-day` |
| TaskBoardResource | Internal | `pages/MyTasks.vue` | `/my-tasks` |
| TaskBoardClient (internal view) | Internal | `pages/Clients.vue` | `/clients` |
| OwnerReviewQueue | Internal | `pages/OwnerQueue.vue` | `/owner-queue` |
| DeliveryPipeline | Internal | `pages/Pipeline.vue` | `/pipeline` |
| StandupRadar | Internal | `pages/Standup.vue` | `/standup` |
| TaskBoardClient (client view) | Client | `pages/ClientTasks.vue` | `/` |
| ClientUATPortal | Client | `pages/ClientUAT.vue` | `/uat` |

- [ ] **Step 1: Write the role-check endpoint**

```python
import frappe


@frappe.whitelist()
def get_role():
	is_internal = bool(frappe.db.exists("Employee", {"user_id": frappe.session.user}))
	return {"is_internal": is_internal}
```

Save as `ob_projects/api/session.py`. If `ob_projects/api/__init__.py` does not already exist, create it empty:

```python
```

(empty file — check with `ls ob_projects/api/` first; if `__init__.py` is already there, leave it untouched)

- [ ] **Step 2: Write the 9 placeholder pages**

Each page follows this exact shape, only `title` changes:

`ob_projects/frontend/src/pages/Home.vue`:
```vue
<template>
	<div class="p-6">
		<h1 class="text-xl font-semibold">{{ title }}</h1>
		<p class="text-gray-500">Coming soon.</p>
	</div>
</template>

<script setup>
const title = 'Home'
</script>
```

`ob_projects/frontend/src/pages/MyDay.vue` — same shape, `const title = 'My Day'`

`ob_projects/frontend/src/pages/MyTasks.vue` — same shape, `const title = 'My Tasks'`

`ob_projects/frontend/src/pages/Clients.vue` — same shape, `const title = 'Clients'`

`ob_projects/frontend/src/pages/OwnerQueue.vue` — same shape, `const title = 'Owner Queue'`

`ob_projects/frontend/src/pages/Pipeline.vue` — same shape, `const title = 'Delivery Pipeline'`

`ob_projects/frontend/src/pages/Standup.vue` — same shape, `const title = 'Standup Radar'`

`ob_projects/frontend/src/pages/ClientTasks.vue` — same shape, `const title = 'My Tasks'`

`ob_projects/frontend/src/pages/ClientUAT.vue` — same shape, `const title = 'UAT Approvals'`

- [ ] **Step 3: Write the internal shell layout**

```vue
<template>
	<div class="flex h-screen">
		<aside class="w-56 shrink-0 border-r border-gray-200 p-4">
			<div class="mb-6 text-lg font-semibold">OB Projects</div>
			<nav class="flex flex-col gap-1">
				<router-link to="/" class="rounded px-2 py-1 hover:bg-gray-100">Home</router-link>
				<router-link to="/my-day" class="rounded px-2 py-1 hover:bg-gray-100">My Day</router-link>
				<router-link to="/my-tasks" class="rounded px-2 py-1 hover:bg-gray-100">My Tasks</router-link>
				<router-link to="/clients" class="rounded px-2 py-1 hover:bg-gray-100">Clients</router-link>
				<router-link to="/owner-queue" class="rounded px-2 py-1 hover:bg-gray-100">Owner Queue</router-link>
				<router-link to="/pipeline" class="rounded px-2 py-1 hover:bg-gray-100">Pipeline</router-link>
				<router-link to="/standup" class="rounded px-2 py-1 hover:bg-gray-100">Standup</router-link>
			</nav>
		</aside>
		<main class="flex-1 overflow-auto">
			<router-view />
		</main>
	</div>
</template>
```

Save as `ob_projects/frontend/src/layouts/InternalLayout.vue`.

- [ ] **Step 4: Write the client shell layout**

```vue
<template>
	<div class="flex h-screen flex-col">
		<header class="flex items-center gap-4 border-b border-gray-200 p-4">
			<div class="font-semibold">OB Projects</div>
			<nav class="flex gap-4">
				<router-link to="/" class="hover:underline">My Tasks</router-link>
				<router-link to="/uat" class="hover:underline">UAT Approvals</router-link>
			</nav>
		</header>
		<main class="flex-1 overflow-auto">
			<router-view />
		</main>
	</div>
</template>
```

Save as `ob_projects/frontend/src/layouts/ClientLayout.vue`.

- [ ] **Step 5: Write the router**

```javascript
import { createRouter, createWebHistory } from 'vue-router'
import InternalLayout from './layouts/InternalLayout.vue'
import ClientLayout from './layouts/ClientLayout.vue'
import Home from './pages/Home.vue'
import MyDay from './pages/MyDay.vue'
import MyTasks from './pages/MyTasks.vue'
import Clients from './pages/Clients.vue'
import OwnerQueue from './pages/OwnerQueue.vue'
import Pipeline from './pages/Pipeline.vue'
import Standup from './pages/Standup.vue'
import ClientTasks from './pages/ClientTasks.vue'
import ClientUAT from './pages/ClientUAT.vue'

const internalRoutes = [
	{
		path: '/',
		component: InternalLayout,
		children: [
			{ path: '', name: 'Home', component: Home },
			{ path: 'my-day', name: 'MyDay', component: MyDay },
			{ path: 'my-tasks', name: 'MyTasks', component: MyTasks },
			{ path: 'clients', name: 'Clients', component: Clients },
			{ path: 'owner-queue', name: 'OwnerQueue', component: OwnerQueue },
			{ path: 'pipeline', name: 'Pipeline', component: Pipeline },
			{ path: 'standup', name: 'Standup', component: Standup },
		],
	},
]

const clientRoutes = [
	{
		path: '/',
		component: ClientLayout,
		children: [
			{ path: '', name: 'ClientTasks', component: ClientTasks },
			{ path: 'uat', name: 'ClientUAT', component: ClientUAT },
		],
	},
]

export function createAppRouter(isInternal) {
	return createRouter({
		history: createWebHistory('/ob-projects'),
		routes: isInternal ? internalRoutes : clientRoutes,
	})
}
```

Save as `ob_projects/frontend/src/router.js`.

- [ ] **Step 6: Wire boot-time role check into `main.js`**

Replace `ob_projects/frontend/src/main.js` entirely:

```javascript
import { createApp } from 'vue'
import { FrappeUI, useCall } from 'frappe-ui'
import App from './App.vue'
import { createAppRouter } from './router'
import './index.css'

async function bootstrap() {
	const roleCheck = useCall({
		url: '/api/method/ob_projects.api.session.get_role',
		method: 'GET',
		immediate: false,
	})
	await roleCheck.fetch()
	const isInternal = Boolean(roleCheck.data?.message?.is_internal)

	const app = createApp(App)
	app.use(FrappeUI)
	app.use(createAppRouter(isInternal))
	app.mount('#app')
}

bootstrap()
```

- [ ] **Step 7: Simplify `App.vue` to a pure router outlet**

Replace `ob_projects/frontend/src/App.vue` entirely:

```vue
<template>
	<router-view />
</template>
```

- [ ] **Step 8: Verify the build**

```bash
cd /workspace/development/project-bench/apps/ob_projects/frontend
yarn build
```

Expected: exits 0, no errors.

- [ ] **Step 9: Structural check — all 9 routes present**

```bash
grep -c "name: '" /workspace/development/project-bench/apps/ob_projects/frontend/src/router.js
```

Expected: `9` (7 internal route names + 2 client route names, matching the table above exactly — no more, no fewer).

- [ ] **Step 10: Commit**

```bash
cd /workspace/development/project-bench/apps/ob_projects
git add frontend/ ob_projects/api/session.py ob_projects/api/__init__.py
git commit -m "feat: add router, role-based shells, and placeholder pages for all 9 screens"
```

(If `ob_projects/api/__init__.py` already existed before this task, drop it from the `git add` — only stage it if this task actually created it.)

---

### Task 3: Wire frappe-ui's Tailwind preset and rebuild shells with real frappe-ui components

**Why this task exists:** Tasks 1-2 shipped a working scaffold, but the live browser check (run by the controller after Task 2) found that neither layout actually uses a `frappe-ui` component — both are raw Tailwind `<div>`/`<a>` markup. Worse, Task 1's Tailwind v4 migration (`@import "tailwindcss";`, no `tailwind.config.js`) dropped the only mechanism that could ever load `frappe-ui`'s own design tokens, so even adding `<Button>`/`<Avatar>` right now would render them unstyled — `frappe-ui`'s components use custom utility classes (`text-ink-gray-8`, `bg-surface-gray-2`, `border-outline-gray-2`, etc.) that only exist via `frappe-ui`'s own Tailwind preset (`frappe-ui/tailwind`, a v3-style preset — this installed `frappe-ui` version, 0.1.278, still declares `"tailwindcss": "^3.2.7"` as its own dependency and its `src/style.css` still uses `@tailwind base/components/utilities;`). Tailwind v4 has an official compatibility bridge for exactly this — the `@config` directive — which is what this task wires in.

**Files:**
- Create: `frontend/tailwind.config.js`
- Modify: `frontend/src/index.css`
- Modify: `frontend/src/layouts/InternalLayout.vue`
- Modify: `frontend/src/layouts/ClientLayout.vue`

**Interfaces:**
- Consumes: `frappe-ui/tailwind` (the preset export, confirmed present at `node_modules/frappe-ui/tailwind/index.js`), `@tailwindcss/forms` (0.5.11, installed) and `@tailwindcss/typography` (0.5.20, installed) which the preset itself depends on — already present in `node_modules`, no new installs needed. Consumes `Button`, `Avatar` from the `frappe-ui` package (verified exports at `frontend/node_modules/frappe-ui/src/index.ts`).
- Produces: both layouts visually styled with real `frappe-ui` design tokens — this is the acceptance bar, not just a clean build (see Step 6, the lesson from Task 1's Tailwind fix round: a clean `yarn build` does not prove the styling actually works).

- [ ] **Step 1: Re-create `tailwind.config.js`, wired to the frappe-ui preset**

```javascript
import frappeUIPreset from 'frappe-ui/tailwind'

/** @type {import('tailwindcss').Config} */
export default {
	presets: [frappeUIPreset],
	content: [
		'./index.html',
		'./src/**/*.{vue,js,ts,jsx,tsx}',
		'./node_modules/frappe-ui/src/**/*.{vue,js,ts}',
	],
}
```

The third `content` entry is load-bearing: `frappe-ui`'s own component files (e.g. `Button.vue`) live under `node_modules/frappe-ui/src/`, and Tailwind only generates CSS for class names it can actually find in a scanned file. Without this entry, `Button`'s `text-ink-gray-8`/`bg-surface-gray-2`/etc. classes never get generated, and the button renders with no visible styling at all — a silent failure that looks identical to a successful build.

- [ ] **Step 2: Load the config from `index.css` via Tailwind v4's compatibility bridge**

Replace the entire contents of `frontend/src/index.css`:

```css
@import "tailwindcss";
@config "../tailwind.config.js";
```

(Order matters — `@import` first, then `@config`, per Tailwind v4's documented legacy-config bridge.)

- [ ] **Step 3: Rebuild `InternalLayout.vue` using real frappe-ui components**

```vue
<template>
	<div class="flex h-screen">
		<aside class="flex w-56 shrink-0 flex-col justify-between border-r border-outline-gray-2 p-4">
			<div>
				<div class="mb-6 text-lg font-semibold text-ink-gray-9">OB Projects</div>
				<nav class="flex flex-col gap-1">
					<Button
						v-for="item in navItems"
						:key="item.route"
						:label="item.label"
						:iconLeft="item.icon"
						:route="item.route"
						variant="ghost"
						theme="gray"
						class="w-full justify-start"
					/>
				</nav>
			</div>
			<Avatar label="U" size="md" />
		</aside>
		<main class="flex-1 overflow-auto">
			<router-view />
		</main>
	</div>
</template>

<script setup>
import { Button, Avatar } from 'frappe-ui'

const navItems = [
	{ label: 'Home', icon: 'home', route: '/' },
	{ label: 'My Day', icon: 'calendar', route: '/my-day' },
	{ label: 'My Tasks', icon: 'check-square', route: '/my-tasks' },
	{ label: 'Clients', icon: 'users', route: '/clients' },
	{ label: 'Owner Queue', icon: 'check-circle', route: '/owner-queue' },
	{ label: 'Pipeline', icon: 'trending-up', route: '/pipeline' },
	{ label: 'Standup', icon: 'activity', route: '/standup' },
]
</script>
```

All 7 icon names (`home`, `calendar`, `check-square`, `users`, `check-circle`, `trending-up`, `activity`) are confirmed present in the installed `feather-icons` package — `Button`'s `iconLeft` prop renders them via its internal `FeatherIcon` sub-component when given a plain string name (verified in `Button.vue`/`FeatherIcon.vue` source). `Button`'s `route` prop navigates via `vue-router`'s `router.push` internally (verified in `Button.vue`'s `handleClick`) — no manual `@click` handler needed.

**Update (post-Task-3 correction):** this plan ended up on Tailwind v3, not v4 (see Task 3 below — no published `frappe-ui` version supports v4). The guidance that used to be here recommended v4's suffix important-modifier (`justify-start!`); that's now backwards. If `class="w-full justify-start"` doesn't actually left-align the label — which the final whole-branch review confirmed happens, because `Button`'s own `justify-center` base class wins on CSS source order — use Tailwind v3's **prefix** form instead: `!justify-start`.

- [ ] **Step 4: Rebuild `ClientLayout.vue` using real frappe-ui components**

```vue
<template>
	<div class="flex h-screen flex-col">
		<header class="flex items-center gap-4 border-b border-outline-gray-2 p-4">
			<div class="font-semibold text-ink-gray-9">OB Projects</div>
			<nav class="flex gap-2">
				<Button
					v-for="item in navItems"
					:key="item.route"
					:label="item.label"
					:iconLeft="item.icon"
					:route="item.route"
					variant="ghost"
					theme="gray"
				/>
			</nav>
		</header>
		<main class="flex-1 overflow-auto">
			<router-view />
		</main>
	</div>
</template>

<script setup>
import { Button } from 'frappe-ui'

const navItems = [
	{ label: 'My Tasks', icon: 'check-square', route: '/' },
	{ label: 'UAT Approvals', icon: 'clipboard', route: '/uat' },
]
</script>
```

- [ ] **Step 5: Verify the build**

```bash
cd /workspace/development/project-bench/apps/ob_projects/frontend
yarn build
```

Expected: exits 0, no errors. Check the generated CSS file size in the output (`../ob_projects/public/frontend/assets/*.css`) — it should be noticeably larger than Task 1's post-fix baseline (6.06 kB), since it now also contains `frappe-ui`'s design-token utilities and the `forms`/`typography` plugin output. A CSS file the same size as before is a sign the preset isn't actually being picked up, even if the build exits 0.

- [ ] **Step 6: Live browser verification (this step cannot be replaced by the build check above)**

Run `bench --site project.localhost clear-cache`, then load `http://project.localhost:8002/ob-projects` in a real browser (as a user with no Employee record, for the client shell) and separately as a user with an Employee record linked (for the internal shell — create one temporarily via `bench console` if none exists, delete it afterward). Confirm, by actually looking at the rendered page:
- Nav items render as visibly styled buttons (rounded corners, hover-appropriate background, an icon to the left of each label) — not unstyled text links.
- The internal shell's `Avatar` renders as a circular badge with "U" inside it.
- No visible layout breakage (icons not rendering as broken squares, no obviously unstyled/black-and-white flash-of-unstyled-content look).

This is a genuine visual check, not a grep or build-exit-code check — the whole reason this task exists is that both of those passed on Tasks 1-2 while the actual visual/styling problem (raw markup, and later, a preset that couldn't possibly be loaded) went undetected.

- [ ] **Step 7: Commit**

```bash
cd /workspace/development/project-bench/apps/ob_projects
git add frontend/tailwind.config.js frontend/src/index.css frontend/src/layouts/InternalLayout.vue frontend/src/layouts/ClientLayout.vue
git commit -m "feat: wire frappe-ui Tailwind preset, rebuild shells with real frappe-ui components"
```

---

## Plan self-review notes

- **Spec coverage:** all 9 screens from the UI design spec's screen inventory (section 6) have a route, a page file, and land in the correct shell (7 internal, 2 client). Both shells (sidebar internal / minimal-topbar client) render with `frappe-ui` components rather than raw markup (as of Task 3) — matching the project's original stated intent to build on Frappe UI. `frontendRoute` matches the spec's `/ob-projects` decision.
- **Known gap flagged by the final whole-branch review, deferred rather than fixed:** spec section 3 calls for the client shell to have a "customer badge (`short_name`) + user menu" — the implemented `ClientLayout.vue` has neither, only a static "OB Projects" wordmark and the two nav tabs. The badge needs `short_name` data (real data-wiring, correctly out of scope here), but the user menu is pure chrome that could have been built now and wasn't — this was a silent gap in the plan's own task specs, not a deliberate deferral, until the final review caught it. Left as-is for this plan; whoever picks up the client-portal work next should treat this as open, not assume it's covered.
- **Explicitly out of scope:** no board/task data wiring (no `useList`/`useDoc` calls against `Task`, no calls to the backend Phase 1 read APIs) — that is a follow-up plan once this scaffold and the backend read APIs are both in place. No `TaskDetailDrawer`, no Kanban columns, no My Day calendar — those are later phases per the PRD's own rollout order. `Avatar`'s `label="U"` is a static placeholder, not the real logged-in user's initials — wiring that up means extending `get_role()` (or a new endpoint) to return the user's name, which is data-wiring, not scaffolding, and belongs to a later phase along with everything else in the "out of scope" list above.
- **Cross-plan file overlap:** `ob_projects/api/__init__.py` may be created by either this plan's Task 2 or the concurrent backend Phase 1 plan's Task 6, whichever implementer runs first — Task 2's Step 1 explicitly checks before creating it, and Step 10's commit only stages it if this task's implementer actually created it.
- **Final step:** Task 3's Step 6 IS the live browser check for this plan (it supersedes the earlier plan of a separate controller-run check after Task 2, since Task 2's own review is what surfaced the need for Task 3 in the first place) — run directly by the controller, not delegated further.
