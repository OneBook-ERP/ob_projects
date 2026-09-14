# OB Projects — CRM-Referenced Frontend UI Upgrades Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Bring four concrete patterns from Frappe CRM's frontend (referenced directly from its source in this same host, `/workspace/development/onebook-bench/apps/crm/frontend`) into OB Projects: real drag-and-drop Kanban, a shared Icon component using the sprite our own build already emits, a read-only Task Detail dialog, and a minimal Settings dialog shell using the same nested-sidebar pattern CRM uses.

**Architecture:** Four independent frontend-only tasks (no backend changes — `transition_task` and `useDoc`'s standard REST document endpoint already cover everything needed). All four build on the existing Phase 0/Phase 2 scaffold and the frappe-ui version already installed (0.1.278) — confirmed by reading the actual `node_modules/frappe-ui/src` source, not assumed from CRM's newer version. One new dependency: `vuedraggable@^4.1.0` (Vue 3 compatible, confirmed via `npm view`).

**Tech Stack:** Vue 3, frappe-ui 0.1.278, `vuedraggable` 4.x (new). No new test framework — verification per task is `yarn build` exit 0 plus a live browser check by the controller at the end (same pattern as every prior frontend plan on this project).

**Spec:** No separate spec doc — this plan follows directly from an in-chat proposal (referencing CRM's `components/Kanban/KanbanView.vue`, `components/Settings/Settings.vue`, `components/Icon.vue`, and `components/Modals/AboutModal.vue`) that the user approved, plus one resolved design decision below.

## Global Constraints

- App: `ob_projects` at `/workspace/development/project-bench/apps/ob_projects`. Branch: `phase1-data-model` (same branch every prior plan on this project has used).
- Every `useCall` must use `/api/v2/method/<dotted.path>` as its `url`, reading results via `.data` directly — never `.data.message`, never plain `/api/method/...`. This has broken twice already on this project.
- `useCall`'s `.fetch()` is a **zero-argument** alias for `execute()` in this frappe-ui version — passing an object to `.fetch({...})` on an already-constructed instance silently discards it. Use `.submit(params)` for parameterized re-fetches on an existing instance, or construct a fresh instance with `params` as a build-time option and call `.fetch()` with zero args.
- No `git commit --amend`/`git reset`/`git rebase`/`git checkout`. Run `git status --short` before staging.
- **Resolved design decision (drag-and-drop legality):** our `cycle_status` state machine is NOT a free-form board like CRM's lead status — `transition_task`'s `ADJACENCY` map only permits specific single-hop moves. Drag-and-drop must therefore validate the drop against a known legal-moves table before calling `transition_task`, and must revert the card to its original position with a toast message on any illegal or ambiguous drop. Never attempt a drag-drop transition that requires a mandatory reason (rejection) — those stay button-driven in Owner Queue, unchanged by this plan.
- The legal drag-drop moves, given the current 5-column grouping (`ob_projects/frontend/src/utils/kanban.js`) and the current `ADJACENCY` map (`ob_projects/api/lifecycle.py`) plus the auto-promote fix already shipped:

  | Drag from column | Drag to column | Only if task's current `cycle_status` is | Resulting `to_status` passed to `transition_task` |
  |---|---|---|---|
  | To Do | In Progress | `Assigned` | `In Progress` |
  | In Progress | In Review | `In Progress` | `Submitted for Review` |
  | In Review | Client | `Submitted for Review` or `Owner Review` | `UAT Queued` |

  Every other cross-column drag (including any move into "Done", any backward move, any move skipping a column, and `To Do`'s `Created` state moving anywhere) is illegal and must revert with a toast. Within-column reordering (e.g. dragging within "To Do") is cosmetic only — do not call `transition_task` for it.

---

### Task 1: Real drag-and-drop Kanban

**Files:**
- Modify: `ob_projects/frontend/package.json` (add `vuedraggable`)
- Modify: `ob_projects/frontend/src/utils/kanban.js`
- Modify: `ob_projects/frontend/src/components/KanbanColumn.vue`
- Modify: `ob_projects/frontend/src/pages/MyTasks.vue`
- Modify: `ob_projects/frontend/src/pages/Clients.vue`

**Interfaces:**
- Consumes: `ob_projects.api.lifecycle.transition_task` (POST, already live) for the actual status change; frappe-ui's `toast` (exported from `frappe-ui`, available via `FrappeUIProvider`'s `ToastProvider` already wrapping the app root) for revert notifications.
- Produces: `KanbanColumn.vue` gains an `@task-moved` emit (or handles the transition internally — implementer's call, but must be consistent across both call sites) that `MyTasks.vue`/`Clients.vue` use to refetch the board after a successful move.

- [ ] **Step 1: Install `vuedraggable`**

```bash
cd /workspace/development/project-bench/apps/ob_projects/frontend
yarn add vuedraggable@^4.1.0
```

- [ ] **Step 2: Add the legal-move lookup to `kanban.js`**

Append to the existing file (keep `CYCLE_STATUS_GROUPS` and `groupTasksByStatus` as they are):

```javascript
const LEGAL_DRAG_MOVES = [
	{ from: 'To Do', to: 'In Progress', requiredStatus: 'Assigned', toStatus: 'In Progress' },
	{ from: 'In Progress', to: 'In Review', requiredStatus: 'In Progress', toStatus: 'Submitted for Review' },
	{ from: 'In Review', to: 'Client', requiredStatus: 'Submitted for Review', toStatus: 'UAT Queued' },
	{ from: 'In Review', to: 'Client', requiredStatus: 'Owner Review', toStatus: 'UAT Queued' },
]

export function resolveDragMove(fromColumnTitle, toColumnTitle, currentCycleStatus) {
	if (fromColumnTitle === toColumnTitle) return null
	const move = LEGAL_DRAG_MOVES.find(
		(m) => m.from === fromColumnTitle && m.to === toColumnTitle && m.requiredStatus === currentCycleStatus
	)
	return move ? move.toStatus : undefined
}
```

`resolveDragMove` returns: `null` if the drag was within the same column (caller should treat as a no-op, not an error), a status string if the move is legal, or `undefined` if the move is illegal (caller must revert and toast).

- [ ] **Step 3: Rewrite `KanbanColumn.vue` to use `vuedraggable`**

Replace its contents entirely:

```vue
<template>
	<div class="w-64 shrink-0">
		<div class="mb-2 text-sm font-semibold text-ink-gray-7">
			{{ title }} <span class="text-ink-gray-4">({{ tasks.length }})</span>
		</div>
		<Draggable
			:list="tasks"
			:group="dragGroup"
			item-key="name"
			class="flex min-h-[40px] flex-col gap-2"
			:data-column-title="title"
			@end="onDragEnd"
		>
			<template #item="{ element: task }">
				<TaskCard :task="task" />
			</template>
		</Draggable>
	</div>
</template>

<script setup>
import Draggable from 'vuedraggable'
import { toast } from 'frappe-ui'
import TaskCard from './TaskCard.vue'
import { resolveDragMove } from '../utils/kanban'

const props = defineProps({
	title: { type: String, required: true },
	tasks: { type: Array, required: true },
	dragGroup: { type: String, default: 'kanban-tasks' },
})

const emit = defineEmits(['moved'])

function onDragEnd(event) {
	const fromColumn = event.from?.dataset?.columnTitle
	const toColumn = event.to?.dataset?.columnTitle
	const task = event.item?.__draggable_context?.element
	if (!task || !fromColumn || !toColumn) return

	const toStatus = resolveDragMove(fromColumn, toColumn, task.cycle_status)

	if (toStatus === null) return // same-column reorder, no-op

	if (toStatus === undefined) {
		toast({
			title: 'That move isn\'t allowed',
			text: `A task can't go from ${fromColumn} to ${toColumn} directly.`,
			icon: 'x',
			iconClasses: 'text-red-600',
		})
		emit('moved') // ask the parent to refetch, which snaps the card back to its real column
		return
	}

	fetch('/api/v2/method/ob_projects.api.lifecycle.transition_task', {
		method: 'POST',
		headers: {
			'Content-Type': 'application/json',
			'X-Frappe-CSRF-Token': window.csrf_token,
		},
		body: JSON.stringify({ task_name: task.name, to_status: toStatus }),
	})
		.then((res) => {
			if (!res.ok) throw new Error('Transition failed')
			emit('moved')
		})
		.catch(() => {
			toast({
				title: 'Could not update task',
				text: 'The task has been reset to its previous column.',
				icon: 'x',
				iconClasses: 'text-red-600',
			})
			emit('moved')
		})
}
</script>
```

**Why a raw `fetch` call here instead of `useCall`:** this handler fires from a plain DOM event callback (`vuedraggable`'s `@end`), not a component's reactive setup — constructing a fresh `useCall` per drag-end is the same valid pattern already used in `OwnerQueue.vue`'s `transition()` function, but a plain `fetch` with the CSRF header (the exact mechanism confirmed working in `ob_projects/www/ob_projects.py`'s boot injection) is simpler here since there is no loading/error UI state to manage beyond the toast. If you prefer using `useCall` for consistency with `OwnerQueue.vue`, that is also acceptable — either is fine, but do not use `.fetch({...})` with an argument on a shared/long-lived instance (the known bug).

- [ ] **Step 4: Wire `MyTasks.vue`'s refetch on move**

Modify the `<KanbanColumn>` usage to listen for `moved`:

```vue
<KanbanColumn v-for="group in groups" :key="group.title" :title="group.title" :tasks="group.tasks" @moved="board.fetch()" />
```

(The rest of `MyTasks.vue` stays as-is — `board` is already the `useCall` instance for `get_resource_board`.)

- [ ] **Step 5: Wire `Clients.vue`'s refetch on move**

Same pattern — `Clients.vue`'s board `useCall` instance is parameterized (`get_client_board` with `customer`), so its refetch must use `.submit({ customer: selectedCustomer })`, not `.fetch()`:

```vue
<KanbanColumn v-for="group in groups" :key="group.title" :title="group.title" :tasks="group.tasks" @moved="board.submit({ customer: selectedCustomer })" />
```

- [ ] **Step 6: Verify the build**

```bash
cd /workspace/development/project-bench/apps/ob_projects/frontend
yarn build
```

Expected: exits 0, no errors.

- [ ] **Step 7: Commit**

```bash
cd /workspace/development/project-bench/apps/ob_projects
git add frontend/package.json frontend/yarn.lock frontend/src/utils/kanban.js frontend/src/components/KanbanColumn.vue frontend/src/pages/MyTasks.vue frontend/src/pages/Clients.vue
git commit -m "feat: add real drag-and-drop to Kanban boards via vuedraggable"
```

---

### Task 2: Shared Icon component using the build's own sprite

**Files:**
- Create: `ob_projects/frontend/src/components/Icon.vue`
- Modify: `ob_projects/frontend/src/layouts/InternalLayout.vue`
- Modify: `ob_projects/frontend/src/layouts/ClientLayout.vue`

**Interfaces:**
- Produces: `Icon.vue`, a generic wrapper taking a single `icon` prop (string sprite-id or a Vue component), replacing the `FeatherIcon`-by-string-name pattern for these two files.
- Independent of Task 1, 3, 4 — different files entirely, can be built in parallel.

- [ ] **Step 1: Confirm the icon sprite exists in the current build output**

```bash
cd /workspace/development/project-bench/apps/ob_projects/frontend
yarn build
ls ../ob_projects/public/frontend/*.svg ../ob_projects/public/frontend/assets/*.svg 2>&1
```

Find wherever the sprite actually lands (it may be `icons.svg` at the `public/frontend/` root, or under `assets/` with a hashed name — check both). Note the exact path found; it's needed to confirm the sprite is genuinely emitted before building `Icon.vue` around it. If no sprite file is found at all, STOP and report BLOCKED — do not guess at a path that may not exist in this exact vite/lucide-icons plugin configuration.

- [ ] **Step 2: Write `Icon.vue`**

```vue
<template>
	<svg
		v-if="typeof icon === 'string'"
		viewBox="0 0 24 24"
		fill="none"
		stroke="currentColor"
		stroke-width="1.5"
		stroke-linecap="round"
		stroke-linejoin="round"
		class="shrink-0"
		v-bind="$attrs"
	>
		<use :href="`#${icon.replace(/^lucide-/, '')}`" />
	</svg>
	<component :is="icon" v-else v-bind="$attrs" />
</template>

<script setup>
defineProps({ icon: { type: [String, Object, Function], required: true } })
</script>
```

This is a direct simplification of CRM's `components/Icon.vue` (dropping the emoji-detection branch, which OB Projects has no use case for) — verify the `<use href="#...">` resolves against the actual sprite path found in Step 1. If the sprite is served from a location that makes a bare `#icon-name` fragment reference not resolve (e.g. the sprite isn't inlined into the page and isn't referenced anywhere, so the browser has no sprite loaded to reference), you will need to also add whatever `<link>`/inline-sprite mechanism actually makes this resolve — check how CRM's own `index.html`/build references its sprite (`grep -rn "icons.svg\|sprite" /workspace/development/onebook-bench/apps/crm/frontend` is a reasonable starting point) before assuming this drop-in works unchanged.

- [ ] **Step 3: Swap `InternalLayout.vue`'s icon usage**

Replace the `<FeatherIcon :name="item.icon" .../>` usage in the `#sidebar-item` slot with `<Icon :icon="item.icon" .../>`, and update the `navItemDefs` icon values from feather names (`'home'`, `'calendar'`, etc.) to whatever the sprite's actual id naming convention is (confirm via the sprite file's contents from Step 1 — likely still `home`, `calendar` etc. if lucide's icon set retains feather-compatible names, but verify rather than assume). Update the import from `FeatherIcon` to the new local `Icon` component.

- [ ] **Step 4: Swap `ClientLayout.vue`'s icon usage**

Same swap for its two nav items (`check-square`, `clipboard`).

- [ ] **Step 5: Verify the build**

```bash
cd /workspace/development/project-bench/apps/ob_projects/frontend
yarn build
```

Expected: exits 0, no errors.

- [ ] **Step 6: Live verification (report this, don't skip it)**

Since this task replaces the actual visible icons in both shells, a `yarn build` exit code does not prove the icons still render (a broken `<use href>` reference renders nothing, silently, with no build error). Describe in your report exactly how you confirmed the icons are visually present after the swap — a screenshot description, a DOM check via a tool available to you, or an explicit note that you could not verify this and it needs the controller's live browser check.

- [ ] **Step 7: Commit**

```bash
cd /workspace/development/project-bench/apps/ob_projects
git add frontend/src/components/Icon.vue frontend/src/layouts/InternalLayout.vue frontend/src/layouts/ClientLayout.vue
git commit -m "feat: replace FeatherIcon-by-name with a shared Icon component using the build's sprite"
```

---

### Task 3: Read-only Task Detail dialog

**Files:**
- Create: `ob_projects/frontend/src/components/TaskDetailDialog.vue`
- Modify: `ob_projects/frontend/src/components/TaskCard.vue`

**Interfaces:**
- Consumes: frappe-ui's `useDoc({ doctype: 'Task', name })` — hits the standard Frappe REST document endpoint (`/api/v2/document/Task/<name>`), which already respects the same permissions as everything else; no new backend endpoint needed.
- Produces: `TaskDetailDialog.vue` accepting `v-model:open` (Boolean) and a `taskName` (String) prop; `TaskCard.vue` gains a click handler opening it.
- Independent of Tasks 1, 2, 4 — different files, can run in parallel. Note: Task 1 also modifies `KanbanColumn.vue` (which renders `TaskCard`) but not `TaskCard.vue` itself — no file overlap with this task.

- [ ] **Step 1: Write `TaskDetailDialog.vue`**

```vue
<template>
	<Dialog v-model:open="open" :options="{ size: 'lg' }">
		<template #body-title>
			<h3 class="text-lg font-semibold text-ink-gray-9">
				{{ task.doc?.subject || 'Loading…' }}
			</h3>
		</template>
		<template #body-content>
			<div v-if="task.doc" class="flex flex-col gap-3">
				<div class="flex items-center gap-2">
					<Badge :label="task.doc.cycle_status" theme="gray" variant="subtle" />
					<Badge v-if="task.doc.bounce_count" :label="`${task.doc.bounce_count} bounces`" theme="red" variant="subtle" />
				</div>
				<div v-if="task.doc.description" class="text-sm text-ink-gray-7" v-html="task.doc.description" />
				<div v-else class="text-sm text-ink-gray-5">No description.</div>
				<div v-if="task.doc.context_module || task.doc.context_doctype" class="text-xs text-ink-gray-5">
					Context: {{ [task.doc.context_module, task.doc.context_doctype, task.doc.context_record].filter(Boolean).join(' / ') }}
				</div>
				<div v-if="task.doc.last_rejection_reason" class="rounded border border-outline-gray-2 p-2 text-xs text-red-600">
					Last rejection: {{ task.doc.last_rejection_reason }}
				</div>
			</div>
			<div v-else class="text-sm text-ink-gray-5">Loading…</div>
		</template>
	</Dialog>
</template>

<script setup>
import { computed } from 'vue'
import { Dialog, Badge, useDoc } from 'frappe-ui'

const props = defineProps({
	taskName: { type: String, default: null },
})

const open = defineModel('open', { type: Boolean, default: false })

const task = useDoc({
	doctype: 'Task',
	name: computed(() => props.taskName || ''),
	immediate: false,
})

import { watch } from 'vue'
watch(
	() => props.taskName,
	(name) => {
		if (name) task.reload?.() ?? task.fetch?.()
	}
)
</script>
```

**Important — verify `useDoc`'s actual reload/refetch method name before finalizing this file.** The sample above guesses at `task.reload?.() ?? task.fetch?.()` defensively because this plan's author has not confirmed `useDoc`'s exact returned shape in the installed frappe-ui version. Read `frontend/node_modules/frappe-ui/src/data-fetching/useDoc/useDoc.ts` yourself, find what the function actually returns (grep for `return {` near the end of the file) and use the real method/property names — remove the defensive `??` fallback once you know the real API, don't leave guessed-at fallback chains in committed code.

- [ ] **Step 2: Wire `TaskCard.vue` to open the dialog on click**

Replace its contents entirely:

```vue
<template>
	<div
		class="cursor-pointer rounded border border-outline-gray-2 p-3 hover:border-outline-gray-3"
		@click="detailOpen = true"
	>
		<div class="flex items-center justify-between">
			<span class="text-sm font-medium text-ink-gray-9">{{ task.subject }}</span>
			<Badge v-if="task.bounce_count" :label="task.bounce_count" theme="red" variant="subtle" />
		</div>
		<div class="mt-1">
			<Badge :label="task.cycle_status" theme="gray" variant="subtle" size="sm" />
		</div>
	</div>
	<TaskDetailDialog v-model:open="detailOpen" :task-name="detailOpen ? task.name : null" />
</template>

<script setup>
import { ref } from 'vue'
import { Badge } from 'frappe-ui'
import TaskDetailDialog from './TaskDetailDialog.vue'

defineProps({ task: { type: Object, required: true } })

const detailOpen = ref(false)
</script>
```

Note the `:task-name="detailOpen ? task.name : null"` — this avoids fetching the doc until the dialog is actually opened, and clears it on close so the dialog doesn't flash stale content the next time a different card is clicked.

**This changes `TaskCard`'s root from a single `<div>` to a multi-root template (the card div + the dialog).** Confirm this doesn't break anything relying on `TaskCard` having exactly one root element (check `KanbanColumn.vue`'s usage — it renders `<TaskCard>` inside a `v-for`, which is fine with Vue 3's fragment support, but if `Task 1`'s `vuedraggable` wrapping has any issue with a multi-root child inside its `#item` slot, that's a real integration risk between this task and Task 1 — flag it in your report if you observe any drag/rendering glitch, don't silently work around it by guessing).

- [ ] **Step 3: Verify the build**

```bash
cd /workspace/development/project-bench/apps/ob_projects/frontend
yarn build
```

Expected: exits 0, no errors.

- [ ] **Step 4: Commit**

```bash
cd /workspace/development/project-bench/apps/ob_projects
git add frontend/src/components/TaskDetailDialog.vue frontend/src/components/TaskCard.vue
git commit -m "feat: add read-only Task Detail dialog, opened from TaskCard click"
```

---

### Task 4: Minimal Settings dialog shell

**Files:**
- Create: `ob_projects/frontend/src/components/Settings/SettingsDialog.vue`
- Create: `ob_projects/frontend/src/components/Settings/ProfileSettings.vue`
- Modify: `ob_projects/frontend/src/layouts/InternalLayout.vue`

**Interfaces:**
- Consumes: frappe-ui's `Dialog`, `SidebarItem`, `Avatar`; `ob_projects.api.session.get_role` (already live) or `frappe.auth.get_logged_user` for the current user's identity — implementer's choice, whichever is simpler and already-proven-working in this codebase (`get_role` is already called elsewhere and known to work).
- Produces: a single-tab settings dialog (just "Profile", showing the logged-in user's name/email, read-only) triggered from the internal sidebar's footer area — a minimal instance of CRM's `Settings.vue` pattern (`Dialog` + internal `SidebarItem` nav + dynamic tab content), not a full port. Do not build more tabs than this — there is nothing else to configure yet in this app, and the point of this task is to establish the reusable pattern, not to fill it with speculative content.

- [ ] **Step 1: Write `ProfileSettings.vue`**

```vue
<template>
	<div class="p-6">
		<div class="text-sm font-semibold text-ink-gray-9">{{ userLabel }}</div>
		<div class="mt-1 text-sm text-ink-gray-5">{{ userEmail }}</div>
	</div>
</template>

<script setup>
import { computed } from 'vue'

const userEmail = computed(() => window.user || 'Unknown')
const userLabel = computed(() => window.full_name || userEmail.value)
</script>
```

**Verify `window.user`/`window.full_name` are actually populated in this app's boot context before relying on them** — check `ob_projects/www/ob_projects.py` (the file that fixed the CSRF token bug) and `frappe.website.utils.get_boot_data()`'s actual return keys (read `apps/frappe/frappe/website/utils.py` around `get_boot_data`, already referenced once on this project) to confirm these two window globals are genuinely set, or use a different, confirmed-working source (e.g. call `ob_projects.api.session.get_role()` and separately fetch the current user's full name via a small inline `useCall` to `frappe.auth.get_logged_user`, or `useDoc({doctype: 'User', name: <email>})` — whichever is simplest and actually works, verified before committing).

- [ ] **Step 2: Write `SettingsDialog.vue`**

```vue
<template>
	<Dialog v-model:open="open" :options="{ size: '3xl' }">
		<template #body>
			<div class="flex h-[32rem]">
				<div class="w-48 shrink-0 border-r border-outline-gray-2 p-2">
					<SidebarItem
						v-for="tab in tabs"
						:key="tab.label"
						:label="tab.label"
						:isActive="activeTab === tab.label"
						:onClick="() => (activeTab = tab.label)"
					/>
				</div>
				<div class="flex-1 overflow-auto">
					<component :is="activeTabComponent" />
				</div>
			</div>
		</template>
	</Dialog>
</template>

<script setup>
import { ref, computed, markRaw } from 'vue'
import { Dialog, SidebarItem } from 'frappe-ui'
import ProfileSettings from './ProfileSettings.vue'

const open = defineModel('open', { type: Boolean, default: false })

const tabs = [{ label: 'Profile', component: markRaw(ProfileSettings) }]
const activeTab = ref(tabs[0].label)
const activeTabComponent = computed(() => tabs.find((t) => t.label === activeTab.value)?.component)
</script>
```

- [ ] **Step 3: Wire a trigger into `InternalLayout.vue`**

Add a settings trigger to the sidebar's `#footer-items` slot, alongside the existing `Avatar`:

```vue
<template #footer-items>
	<div class="flex items-center gap-2 px-2">
		<Avatar label="U" size="md" @click="settingsOpen = true" class="cursor-pointer" />
	</div>
	<SettingsDialog v-model:open="settingsOpen" />
</template>
```

Add `import SettingsDialog from '../components/Settings/SettingsDialog.vue'` and `const settingsOpen = ref(false)` (with `ref` imported from `vue`) to the `<script setup>` block. Do not restructure anything else already in `InternalLayout.vue` from Task 2 or earlier — this is an additive change.

- [ ] **Step 4: Verify the build**

```bash
cd /workspace/development/project-bench/apps/ob_projects/frontend
yarn build
```

Expected: exits 0, no errors.

- [ ] **Step 5: Commit**

```bash
cd /workspace/development/project-bench/apps/ob_projects
git add frontend/src/components/Settings/ frontend/src/layouts/InternalLayout.vue
git commit -m "feat: add minimal Settings dialog shell (Profile tab only)"
```

---

## Plan self-review notes

- **Spec coverage:** all four items from the approved in-chat proposal have a task: drag-and-drop Kanban (Task 1), shared Icon component (Task 2), Task Detail dialog (Task 3), Settings dialog shell (Task 4).
- **Resolved ambiguity carried into the plan, not left for an implementer to guess:** the drag-and-drop legality table (Global Constraints) was worked out from the actual `ADJACENCY` map and actual `CYCLE_STATUS_GROUPS`, not assumed — this is the single highest-risk piece of this plan (a wrong mapping would either silently allow invalid transitions the backend would then reject with a confusing error, or block moves that should be legal).
- **Explicitly out of scope:** no free-form drag between any two columns (rejected by design, see Global Constraints); no full port of CRM's `Settings.vue` (7 tab groups, 20+ sub-pages) — this app has nothing to configure yet, so Task 4 is deliberately a one-tab skeleton; no write actions in the Task Detail dialog (that's PRD Phase 8's `TaskDetailDrawer`, this is a read-only preview pulled forward); no icon sprite verification skipped — Task 2 explicitly requires confirming the sprite exists and resolves before assuming the `Icon.vue` port works, since a silently-broken icon reference has no build-time signal.
- **Cross-task file overlap:** Task 1 and Task 3 both touch files that render `TaskCard` (Task 1 modifies `KanbanColumn.vue` which renders it; Task 3 modifies `TaskCard.vue` itself) — no literal file conflict, but Task 3's note about multi-root `TaskCard` templates interacting with Task 1's `vuedraggable` wrapping is a real integration risk flagged for both implementers to watch for. Task 2 and Task 4 both modify `InternalLayout.vue` — dispatch these two sequentially (Task 2 then Task 4, or vice versa), never in parallel, per this project's established one-implementer-per-shared-file rule.
- **Parallelization:** Task 3 is fully independent of all others (different files entirely, only reads `TaskCard.vue` which Task 1 doesn't touch). Task 1 is independent of Tasks 2 and 4's shared file. Tasks 2 and 4 share `InternalLayout.vue` and must run sequentially relative to each other.
