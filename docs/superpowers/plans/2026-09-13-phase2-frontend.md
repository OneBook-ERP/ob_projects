# OB Projects — Phase 2 Frontend: Wire All 9 Screens to Real Data Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace every "Coming soon." placeholder from Phase 0 with real data, using the read APIs from Phase 1 and the new backend work from the sibling Phase 2 Backend plan (which this plan depends on for `transition_task`, `get_home_summary`, `get_my_day`, `get_delivery_pipeline`, `get_standup_radar`, `respond_to_uat`).

**Architecture:** Two new shared components (`TaskCard.vue`, `KanbanColumn.vue`) plus a small grouping utility, then one task per screen (or small group of screens) wiring `frappe-ui`'s `useCall` to the relevant backend endpoint. No new routes, no new layouts — those are Phase 0's, untouched here.

**Tech Stack:** Vue 3, `frappe-ui`, Tailwind v3 (per Phase 0's corrected setup). No new test framework — verification per task is `yarn build` exit 0; one consolidated live browser check across all 9 pages happens once, run by the controller, at the end of this plan (same pattern Phase 0 used).

**Spec:** `docs/superpowers/specs/2026-09-13-phase2-data-wiring-design.md` section 4.

## Global Constraints

- App: `ob_projects` at `/workspace/development/project-bench/apps/ob_projects`. Branch: `phase1-data-model` (shared with the concurrent Phase 2 Backend plan — this plan's files, `frontend/` only, don't overlap that plan's `ob_projects/api/`, `ob_projects/tests/` files, so both can commit to the same branch safely).
- **Load-bearing API-calling convention, learned the hard way in Phase 0:** `frappe-ui`'s `useCall` unwraps the `"data"` key from the raw HTTP response, not `"message"`. Frappe's `/api/method/...` (v1) puts the payload under `response["message"]`; `/api/v2/method/...` puts it under `response["data"]`. **Every `useCall` in this plan MUST use `/api/v2/method/<dotted.path>` as its `url`, and read the result via `.data` directly** (e.g. `board.data`, not `board.data.message`) — using `/api/method/...` here would silently make every call resolve to `null` while still passing a clean `yarn build`. See `ob_projects/frontend/src/main.js` for the existing, working reference usage of this exact pattern.
- No new test framework. Verification per task: `yarn build` exits 0. The final live browser check (all 9 pages, both shells) is the controller's job at the end of this plan, not any individual task's.
- No `git commit --amend`/`git reset`/`git rebase`/`git checkout`. Run `git status --short` before staging; the concurrent backend plan may have unrelated changes in the working tree — leave them alone.
- Backend endpoints this plan calls, all already implemented (5 from Phase 1, already merged) or being implemented concurrently by the sibling Phase 2 Backend plan (7 new ones) — if a task in this plan needs an endpoint that doesn't exist yet on the dev site, that's expected; the endpoint's own plan handles migrating it in. Frontend tasks don't need to wait for backend tasks to be *reviewed*, only to *exist* on the site being tested against (`project.localhost`) — check with `bench --site project.localhost console` (`import ob_projects.api.<module>` or similar) if a task seems blocked on a missing endpoint.

---

### Task 1: Shared components + Home + My Day

**Files:**
- Create: `ob_projects/frontend/src/components/TaskCard.vue`
- Create: `ob_projects/frontend/src/components/KanbanColumn.vue`
- Create: `ob_projects/frontend/src/utils/kanban.js`
- Modify: `ob_projects/frontend/src/pages/Home.vue`
- Modify: `ob_projects/frontend/src/pages/MyDay.vue`

**Interfaces:**
- Produces: `TaskCard` (prop: `task: Object`), `KanbanColumn` (props: `title: String`, `tasks: Array`), `groupTasksByStatus(tasks: Array) -> [{title, tasks}]` from `kanban.js` — all three consumed by Tasks 2 and 3.
- Consumes: `ob_projects.api.boards.get_home_summary` (GET), `ob_projects.api.boards.get_my_day` (GET) — both from the sibling backend plan.

- [ ] **Step 1: Write `TaskCard.vue`**

```vue
<template>
	<div class="rounded border border-outline-gray-2 p-3">
		<div class="flex items-center justify-between">
			<span class="text-sm font-medium text-ink-gray-9">{{ task.subject }}</span>
			<span
				v-if="task.bounce_count"
				class="rounded-full bg-surface-red-2 px-2 py-0.5 text-xs text-red-700"
			>
				{{ task.bounce_count }}
			</span>
		</div>
		<div class="mt-1 text-xs text-ink-gray-5">{{ task.cycle_status }}</div>
	</div>
</template>

<script setup>
defineProps({ task: { type: Object, required: true } })
</script>
```

- [ ] **Step 2: Write `KanbanColumn.vue`**

```vue
<template>
	<div class="w-64 shrink-0">
		<div class="mb-2 text-sm font-semibold text-ink-gray-7">
			{{ title }} <span class="text-ink-gray-4">({{ tasks.length }})</span>
		</div>
		<div class="flex flex-col gap-2">
			<TaskCard v-for="task in tasks" :key="task.name" :task="task" />
		</div>
	</div>
</template>

<script setup>
import TaskCard from './TaskCard.vue'

defineProps({
	title: { type: String, required: true },
	tasks: { type: Array, required: true },
})
</script>
```

- [ ] **Step 3: Write `kanban.js`**

```javascript
export const CYCLE_STATUS_GROUPS = [
	{ title: 'To Do', statuses: ['Created', 'Assigned'] },
	{ title: 'In Progress', statuses: ['In Progress', 'Owner Rejected', 'Client Rejected'] },
	{ title: 'In Review', statuses: ['Submitted for Review', 'Owner Review'] },
	{ title: 'Client', statuses: ['UAT Queued', 'Client Review'] },
	{ title: 'Done', statuses: ['Client Approved', 'Closed'] },
]

export function groupTasksByStatus(tasks) {
	return CYCLE_STATUS_GROUPS.map((group) => ({
		title: group.title,
		tasks: tasks.filter((task) => group.statuses.includes(task.cycle_status)),
	}))
}
```

- [ ] **Step 4: Wire `Home.vue`**

Replace its contents entirely:

```vue
<template>
	<div class="p-6">
		<div class="mb-6 grid grid-cols-3 gap-4">
			<div class="rounded border border-outline-gray-2 p-4">
				<div class="text-2xl font-semibold text-ink-gray-9">{{ summary.data?.due_today ?? '-' }}</div>
				<div class="text-xs text-ink-gray-5">Due today</div>
			</div>
			<div class="rounded border border-outline-gray-2 p-4">
				<div class="text-2xl font-semibold text-ink-gray-9">{{ summary.data?.overdue ?? '-' }}</div>
				<div class="text-xs text-ink-gray-5">Overdue</div>
			</div>
			<div class="rounded border border-outline-gray-2 p-4">
				<div class="text-2xl font-semibold text-ink-gray-9">{{ summary.data?.completion_pct ?? '-' }}%</div>
				<div class="text-xs text-ink-gray-5">Completed today</div>
			</div>
		</div>
		<div class="rounded border border-dashed border-outline-gray-2 p-4 text-sm text-ink-gray-5">
			Streak tracking coming in a later phase.
		</div>
	</div>
</template>

<script setup>
import { useCall } from 'frappe-ui'

const summary = useCall({
	url: '/api/v2/method/ob_projects.api.boards.get_home_summary',
	method: 'GET',
	immediate: true,
})
</script>
```

- [ ] **Step 5: Wire `MyDay.vue`**

Replace its contents entirely:

```vue
<template>
	<div class="p-6">
		<div v-if="!(day.data || []).length" class="text-sm text-ink-gray-5">Nothing scheduled for today.</div>
		<div v-for="task in day.data || []" :key="task.name" class="mb-2 rounded border border-outline-gray-2 p-3">
			<div class="text-sm font-medium text-ink-gray-9">{{ task.subject }}</div>
			<div class="text-xs text-ink-gray-5">
				{{ formatTime(task.planned_start) }} – {{ formatTime(task.planned_end) }}
			</div>
		</div>
	</div>
</template>

<script setup>
import { useCall } from 'frappe-ui'

const today = new Date().toISOString().slice(0, 10)

const day = useCall({
	url: '/api/v2/method/ob_projects.api.boards.get_my_day',
	method: 'GET',
	params: { date: today },
	immediate: true,
})

function formatTime(value) {
	if (!value) return '—'
	return new Date(value.replace(' ', 'T')).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
}
</script>
```

- [ ] **Step 6: Verify the build**

```bash
cd /workspace/development/project-bench/apps/ob_projects/frontend
yarn build
```

Expected: exits 0, no errors. (If `get_home_summary`/`get_my_day` don't exist on `project.localhost` yet because the sibling backend plan hasn't landed them, the build still succeeds — this is a build-time check only, not a runtime one.)

- [ ] **Step 7: Commit**

```bash
cd /workspace/development/project-bench/apps/ob_projects
git add frontend/src/components/TaskCard.vue frontend/src/components/KanbanColumn.vue frontend/src/utils/kanban.js frontend/src/pages/Home.vue frontend/src/pages/MyDay.vue
git commit -m "feat: wire Home and My Day to real data, add TaskCard/KanbanColumn"
```

---

### Task 2: My Tasks (resource board)

**Files:**
- Modify: `ob_projects/frontend/src/pages/MyTasks.vue`

**Interfaces:**
- Consumes: `TaskCard`, `KanbanColumn`, `groupTasksByStatus` (Task 1); `ob_projects.api.boards.get_resource_board` (GET, Phase 1, already live).

- [ ] **Step 1: Wire `MyTasks.vue`**

Replace its contents entirely:

```vue
<template>
	<div class="flex gap-4 overflow-x-auto p-6">
		<KanbanColumn v-for="group in groups" :key="group.title" :title="group.title" :tasks="group.tasks" />
	</div>
</template>

<script setup>
import { computed } from 'vue'
import { useCall } from 'frappe-ui'
import KanbanColumn from '../components/KanbanColumn.vue'
import { groupTasksByStatus } from '../utils/kanban'

const board = useCall({
	url: '/api/v2/method/ob_projects.api.boards.get_resource_board',
	method: 'GET',
	immediate: true,
})

const groups = computed(() => groupTasksByStatus(board.data || []))
</script>
```

- [ ] **Step 2: Verify the build**

```bash
cd /workspace/development/project-bench/apps/ob_projects/frontend
yarn build
```

Expected: exits 0, no errors.

- [ ] **Step 3: Commit**

```bash
cd /workspace/development/project-bench/apps/ob_projects
git add frontend/src/pages/MyTasks.vue
git commit -m "feat: wire My Tasks to get_resource_board"
```

---

### Task 3: Clients (customer picker + client board)

**Files:**
- Modify: `ob_projects/frontend/src/pages/Clients.vue`

**Interfaces:**
- Consumes: `KanbanColumn`, `groupTasksByStatus` (Task 1); `ob_projects.api.boards.get_client_board` (GET, Phase 1, already live); core `Customer` doctype via `frappe-ui`'s `useList`.
- Independent of Task 2 — parallelizable, different file.

- [ ] **Step 1: Wire `Clients.vue`**

Replace its contents entirely:

```vue
<template>
	<div class="p-6">
		<select
			v-model="selectedCustomer"
			class="mb-4 rounded border border-outline-gray-2 p-2 text-sm"
			@change="board.fetch({ customer: selectedCustomer })"
		>
			<option value="" disabled>Select a customer</option>
			<option v-for="customer in customers.data || []" :key="customer.name" :value="customer.name">
				{{ customer.customer_name }}
			</option>
		</select>
		<div v-if="selectedCustomer" class="flex gap-4 overflow-x-auto">
			<KanbanColumn v-for="group in groups" :key="group.title" :title="group.title" :tasks="group.tasks" />
		</div>
	</div>
</template>

<script setup>
import { ref, computed } from 'vue'
import { useList } from 'frappe-ui'
import { useCall } from 'frappe-ui'
import KanbanColumn from '../components/KanbanColumn.vue'
import { groupTasksByStatus } from '../utils/kanban'

const selectedCustomer = ref('')

const customers = useList({
	doctype: 'Customer',
	fields: ['name', 'customer_name'],
})

const board = useCall({
	url: '/api/v2/method/ob_projects.api.boards.get_client_board',
	method: 'GET',
	immediate: false,
})

const groups = computed(() => groupTasksByStatus(board.data || []))
</script>
```

**Note:** `useList`'s reactive list is documented in this repo's `frappe-app-dev` skill (`frontend-vue.md`) as `expenses.data` for a doctype named `Expense`; confirm the actual property name on the installed `frappe-ui` version matches (`customers.data`) by checking `frontend/node_modules/frappe-ui/src/resources/` if the build errors on this — the composable's exact reactive-property name occasionally differs between `frappe-ui` versions.

- [ ] **Step 2: Verify the build**

```bash
cd /workspace/development/project-bench/apps/ob_projects/frontend
yarn build
```

Expected: exits 0, no errors.

- [ ] **Step 3: Commit**

```bash
cd /workspace/development/project-bench/apps/ob_projects
git add frontend/src/pages/Clients.vue
git commit -m "feat: wire Clients to get_client_board with customer picker"
```

---

### Task 4: Owner Queue (approve/reject actions)

**Files:**
- Modify: `ob_projects/frontend/src/pages/OwnerQueue.vue`

**Interfaces:**
- Consumes: `ob_projects.api.boards.get_owner_queue` (GET, Phase 1, already live); `ob_projects.api.lifecycle.transition_task` (POST, sibling backend plan's Task 1).
- Independent of Tasks 2-3 — parallelizable.

- [ ] **Step 1: Wire `OwnerQueue.vue`**

Replace its contents entirely:

```vue
<template>
	<div class="p-6">
		<div v-if="!(queue.data || []).length" class="text-sm text-ink-gray-5">Nothing waiting for review.</div>
		<div
			v-for="task in queue.data || []"
			:key="task.name"
			class="mb-3 rounded border border-outline-gray-2 p-4"
		>
			<div class="flex items-center justify-between">
				<div>
					<div class="font-medium text-ink-gray-9">{{ task.subject }}</div>
					<div class="text-xs text-ink-gray-5">{{ task.cycle_status }}</div>
					<div v-if="task.last_rejection_reason" class="mt-1 text-xs text-red-600">
						Last rejection: {{ task.last_rejection_reason }}
					</div>
				</div>
				<div class="flex gap-2">
					<Button label="Approve" theme="green" variant="subtle" @click="approve(task.name)" />
					<Button label="Reject" theme="red" variant="subtle" @click="openReject(task.name)" />
				</div>
			</div>
			<div v-if="rejectingTask === task.name" class="mt-3 flex gap-2">
				<input
					v-model="rejectReason"
					type="text"
					placeholder="Reason for rejection (required)"
					class="flex-1 rounded border border-outline-gray-2 p-2 text-sm"
				/>
				<Button
					label="Confirm Reject"
					theme="red"
					variant="solid"
					:disabled="!rejectReason"
					@click="confirmReject(task.name)"
				/>
			</div>
		</div>
	</div>
</template>

<script setup>
import { ref } from 'vue'
import { Button, useCall } from 'frappe-ui'

const queue = useCall({
	url: '/api/v2/method/ob_projects.api.boards.get_owner_queue',
	method: 'GET',
	immediate: true,
})

const rejectingTask = ref(null)
const rejectReason = ref('')

function approve(taskName) {
	transition(taskName, 'UAT Queued')
}

function openReject(taskName) {
	rejectingTask.value = taskName
	rejectReason.value = ''
}

function confirmReject(taskName) {
	transition(taskName, 'Owner Rejected', rejectReason.value)
	rejectingTask.value = null
}

function transition(taskName, toStatus, reason) {
	const call = useCall({
		url: '/api/v2/method/ob_projects.api.lifecycle.transition_task',
		method: 'POST',
		params: { task_name: taskName, to_status: toStatus, reason },
		immediate: false,
		onSuccess: () => queue.fetch(),
	})
	call.fetch()
}
</script>
```

- [ ] **Step 2: Verify the build**

```bash
cd /workspace/development/project-bench/apps/ob_projects/frontend
yarn build
```

Expected: exits 0, no errors.

- [ ] **Step 3: Commit**

```bash
cd /workspace/development/project-bench/apps/ob_projects
git add frontend/src/pages/OwnerQueue.vue
git commit -m "feat: wire Owner Queue with approve/reject actions"
```

---

### Task 5: Delivery Pipeline

**Files:**
- Modify: `ob_projects/frontend/src/pages/Pipeline.vue`

**Interfaces:**
- Consumes: `ob_projects.api.boards.get_delivery_pipeline` (GET, sibling backend plan's Task 5).
- Independent of Tasks 2-4 — parallelizable.

- [ ] **Step 1: Wire `Pipeline.vue`**

Replace its contents entirely:

```vue
<template>
	<div class="p-6">
		<div v-for="(projects, stage) in pipeline.data || {}" :key="stage" class="mb-4">
			<div class="mb-2 text-sm font-semibold text-ink-gray-7">{{ stage }} ({{ projects.length }})</div>
			<div class="flex flex-col gap-2">
				<div
					v-for="project in projects"
					:key="project.name"
					class="rounded border border-outline-gray-2 p-3 text-sm text-ink-gray-9"
				>
					{{ project.project_name }}
				</div>
			</div>
		</div>
	</div>
</template>

<script setup>
import { useCall } from 'frappe-ui'

const pipeline = useCall({
	url: '/api/v2/method/ob_projects.api.boards.get_delivery_pipeline',
	method: 'GET',
	immediate: true,
})
</script>
```

- [ ] **Step 2: Verify the build**

```bash
cd /workspace/development/project-bench/apps/ob_projects/frontend
yarn build
```

Expected: exits 0, no errors.

- [ ] **Step 3: Commit**

```bash
cd /workspace/development/project-bench/apps/ob_projects
git add frontend/src/pages/Pipeline.vue
git commit -m "feat: wire Delivery Pipeline to get_delivery_pipeline"
```

---

### Task 6: Standup Radar

**Files:**
- Modify: `ob_projects/frontend/src/pages/Standup.vue`

**Interfaces:**
- Consumes: `ob_projects.api.boards.get_standup_radar` (GET, sibling backend plan's Task 6).
- Independent of Tasks 2-5 — parallelizable.

- [ ] **Step 1: Wire `Standup.vue`**

Replace its contents entirely:

```vue
<template>
	<div class="p-6">
		<div v-if="!(radar.data || []).length" class="text-sm text-ink-gray-5">Nothing on the radar.</div>
		<div v-for="task in radar.data || []" :key="task.name" class="mb-2 rounded border border-outline-gray-2 p-3">
			<div class="flex items-center justify-between">
				<span class="text-sm font-medium text-ink-gray-9">{{ task.subject }}</span>
				<span
					v-if="task.bounce_count"
					class="rounded-full bg-surface-red-2 px-2 py-0.5 text-xs text-red-700"
				>
					{{ task.bounce_count }} bounces
				</span>
			</div>
			<div class="text-xs text-ink-gray-5">{{ task.cycle_status }}</div>
		</div>
	</div>
</template>

<script setup>
import { useCall } from 'frappe-ui'

const radar = useCall({
	url: '/api/v2/method/ob_projects.api.boards.get_standup_radar',
	method: 'GET',
	immediate: true,
})
</script>
```

- [ ] **Step 2: Verify the build**

```bash
cd /workspace/development/project-bench/apps/ob_projects/frontend
yarn build
```

Expected: exits 0, no errors.

- [ ] **Step 3: Commit**

```bash
cd /workspace/development/project-bench/apps/ob_projects
git add frontend/src/pages/Standup.vue
git commit -m "feat: wire Standup Radar to get_standup_radar"
```

---

### Task 7: Client shell — customer resolution + client board + UAT portal

**Files:**
- Modify: `ob_projects/api/session.py`
- Modify: `ob_projects/frontend/src/pages/ClientTasks.vue`
- Modify: `ob_projects/frontend/src/pages/ClientUAT.vue`

**Interfaces:**
- Produces: `get_role()`'s response gains a `customer` key (`null` for internal users), resolved via the standard Frappe `Contact` → `Dynamic Link` mechanism (a Website User's `Contact` record links to their `Customer` via a `Dynamic Link` row with `link_doctype="Customer"`).
- Consumes: `ob_projects.api.boards.get_client_board` (GET, Phase 1, already live, same endpoint Task 3 uses — just called with the client's own customer instead of a picker), `ob_projects.api.boards.get_uat_queue` (GET, Phase 1) and `ob_projects.api.uat.respond_to_uat` (POST, sibling backend plan's Task 7).
- Independent of Tasks 2-6 — parallelizable, though it touches `session.py` which Task 1-6 don't.

- [ ] **Step 1: Extend `get_role()` to resolve the caller's customer**

Replace `ob_projects/api/session.py` entirely:

```python
import frappe


@frappe.whitelist()
def get_role():
	is_internal = bool(frappe.db.exists("Employee", {"user_id": frappe.session.user}))
	customer = None
	if not is_internal:
		contact_name = frappe.db.get_value(
			"Contact Email", {"email_id": frappe.session.user}, "parent"
		)
		if contact_name:
			customer = frappe.db.get_value(
				"Dynamic Link",
				{"parenttype": "Contact", "parent": contact_name, "link_doctype": "Customer"},
				"link_name",
			)
	return {"is_internal": is_internal, "customer": customer}
```

- [ ] **Step 2: Wire `ClientTasks.vue`**

Replace its contents entirely:

```vue
<template>
	<div class="p-6">
		<div v-if="!(board.data || []).length" class="text-sm text-ink-gray-5">No tasks yet.</div>
		<TaskCard v-for="task in board.data || []" :key="task.name" :task="task" class="mb-2" />
	</div>
</template>

<script setup>
import { watch } from 'vue'
import { useCall } from 'frappe-ui'
import TaskCard from '../components/TaskCard.vue'

const role = useCall({
	url: '/api/v2/method/ob_projects.api.session.get_role',
	method: 'GET',
	immediate: true,
})

const board = useCall({
	url: '/api/v2/method/ob_projects.api.boards.get_client_board',
	method: 'GET',
	immediate: false,
})

watch(
	() => role.data?.customer,
	(customer) => {
		if (customer) board.fetch({ customer })
	}
)
</script>
```

- [ ] **Step 3: Wire `ClientUAT.vue`**

Replace its contents entirely:

```vue
<template>
	<div class="p-6">
		<div v-if="!(queue.data || []).length" class="text-sm text-ink-gray-5">Nothing awaiting your approval.</div>
		<div
			v-for="entry in queue.data || []"
			:key="entry.name"
			class="mb-3 rounded border border-outline-gray-2 p-4"
		>
			<div class="text-sm font-medium text-ink-gray-9">{{ entry.subject }}</div>
			<div class="mt-2 flex gap-2">
				<Button label="Approve" theme="green" variant="subtle" @click="respond(entry.name, 'Approved')" />
				<Button label="Reject" theme="red" variant="subtle" @click="respond(entry.name, 'Rejected')" />
			</div>
		</div>
	</div>
</template>

<script setup>
import { watch } from 'vue'
import { Button, useCall } from 'frappe-ui'

const role = useCall({
	url: '/api/v2/method/ob_projects.api.session.get_role',
	method: 'GET',
	immediate: true,
})

const queue = useCall({
	url: '/api/v2/method/ob_projects.api.boards.get_uat_queue',
	method: 'GET',
	immediate: false,
})

watch(
	() => role.data?.customer,
	(customer) => {
		if (customer) queue.fetch({ customer })
	}
)

function respond(name, decision) {
	const call = useCall({
		url: '/api/v2/method/ob_projects.api.uat.respond_to_uat',
		method: 'POST',
		params: { name, client_decision: decision },
		immediate: false,
		onSuccess: () => queue.fetch({ customer: role.data.customer }),
	})
	call.fetch()
}
</script>
```

- [ ] **Step 4: Verify the build**

```bash
cd /workspace/development/project-bench/apps/ob_projects/frontend
yarn build
```

Expected: exits 0, no errors.

- [ ] **Step 5: Commit**

```bash
cd /workspace/development/project-bench/apps/ob_projects
git add ob_projects/api/session.py frontend/src/pages/ClientTasks.vue frontend/src/pages/ClientUAT.vue
git commit -m "feat: resolve client customer via Contact link, wire client shell to real data"
```

---

## Plan self-review notes

- **Spec coverage:** all 9 screens from the Phase 2 design spec section 4 have a task. `TaskCard`/`KanbanColumn` (section 4's "new shared components") are built once in Task 1 and reused by Tasks 2 and 3.
- **Explicitly out of scope:** `vue-cal` calendar widget for My Day (a simple list instead, per the design spec's disclosed deferral), streak/heatmap on Home (placeholder text, per the design spec), Task Detail Drawer (no task in this plan opens one — clicking a `TaskCard` does nothing yet, which is fine, that's Phase 8).
- **Parallelization:** Task 1 must land first (Tasks 2-7 all import from it). After that, Tasks 2, 3, 4, 5, 6 are mutually independent (different page files, no shared state) — five workers could take one screen each in parallel, same as Phase 1's board APIs were. Task 7 touches `session.py` (not touched by any other task in this plan) plus its own two page files — independent of Tasks 2-6, but note it depends on the sibling backend plan's `respond_to_uat` existing to be *meaningfully tested* (the build will succeed regardless).
- **Final step not in this plan:** a live browser check of all 9 pages (both shells, using real seeded data — a Project, a few Tasks in different `cycle_status` values, a Customer with a linked Contact for the client-shell check) happens once, after every task here and every task in the sibling backend plan are reviewed clean, run directly by the controller — matching the Phase 0 pattern exactly.
