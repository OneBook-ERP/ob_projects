# OB Projects — UI Beta Rebuild (Phases A–D)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans. Steps use checkbox (`- [ ]`) syntax.

**Goal:** Take the app from "renders" to "operable beta": every create/edit/assign/transition path lives in the SPA (zero Desk visits), the `cycle_status` machine reaches `Closed`, and all nine screens share one design system at MS-Planner-grade fidelity.

**Source review:** `docs/superpowers/reviews/2026-09-14-ui-review.md` is superseded by the published review artifact; the 34 findings are referenced below by id (B1–B8 blockers, D1–D7 data-flow, F1–F19 fidelity).

**Prior art this builds on:** `2026-09-13-ob-projects-ui-design.md` (screen/nav spec — still authoritative for the 5-column grouping and the URL-synced drawer), `2026-09-13-phase2-*` (data wiring), `2026-09-14-crm-referenced-ui-upgrades.md` (drag-and-drop, Icon, detail dialog, Settings shell — all shipped).

## Global Constraints

- App: `/workspace/development/project-bench/apps/ob_projects`. Site: `project.localhost`, live at `http://project.localhost:8002/ob-projects`.
- Every `useCall` uses `/api/v2/method/<dotted.path>` and reads `.data` directly — never `.data.message`, never plain `/api/method/`. Broken twice on this project already.
- `useCall().fetch()` in frappe-ui 0.1.278 is **zero-argument**. Use `.submit(params)` for parameterised refetches on an existing instance.
- No new UI dependency. frappe-ui 0.1.278 already ships `ListView`, `Autocomplete`, `Combobox`, `Select`, `DatePicker`, `Calendar`, `Tabs`, `TabButtons`, `TextEditor`, `FileUploader`, `Progress`, `CircularProgressBar`, `CommandPalette`, `Charts`, `Dropdown`, `ListFilter`, `Tooltip`.
- Status moves go through `transition_task` only. No endpoint accepts `cycle_status` as a writable field.
- No `git commit --amend` / `reset` / `rebase` / `checkout`. `git status --short` before staging.
- **Design decision (locked):** keep the 11-state gated lifecycle and the UAT sign-off loop. Borrow Planner's *affordances* (inline quick-add, checklist, detail pane, group-by, filters, card density), not its free-form board.

## Verification, every phase

```bash
cd /workspace/development/project-bench/apps/ob_projects/frontend && yarn build   # must exit 0
cd /workspace/development/project-bench && bench --site project.localhost run-tests --app ob_projects
# then a live walkthrough at http://project.localhost:8002/ob-projects
```

---

## Phase A — Create in the app, close the lifecycle

Fixes B1–B6, D1–D3, and the B7/B8 permission foundation. Blocking: nothing else is testable in-app until this lands.

**Files**
- Create: `ob_projects/api/tasks.py`, `ob_projects/tests/test_api_tasks.py`
- Modify: `ob_projects/api/lifecycle.py`, `ob_projects/api/uat.py`, `ob_projects/api/session.py`, `ob_projects/hooks.py`
- Modify: `ob_projects/ob_projects/doctype/client_uat_queue/client_uat_queue.json`, `.../task_cycle_log/task_cycle_log.json`
- Create: `frontend/src/components/QuickAddRow.vue`, `NewTaskDialog.vue`, `NewProjectDialog.vue`, `NewClientDialog.vue`
- Modify: `frontend/src/components/KanbanColumn.vue`, `TaskCard.vue`, `frontend/src/pages/MyTasks.vue`, `Clients.vue`, `MyDay.vue`, `Pipeline.vue`

### Backend

- [ ] **A1 — `api/tasks.py: quick_add_task(subject, project, assignee=None, planned_date=None, task_type=None, checklist=None)`**
  Insert Task (`cycle_status="Created"`, `project_owner` fetched from Project). If `assignee` given, create the `ToDo` (`reference_type="Task"`, `reference_name`, `allocated_to`, `status="Open"`) and drive `Created → Assigned` via `transition_task` in the same call. If `checklist` given (list of label strings), append `Task Checklist Item` rows. Return the same field set the board endpoints return, so the caller can insert the card optimistically.
  Permission: `frappe.has_permission("Task", "create")` **and** read permission on the Project.

- [ ] **A2 — `api/tasks.py: assign_task(task_name, assignee)`**
  Close any existing open ToDo for this task, create the new one, and if `cycle_status == "Created"` drive `Created → Assigned` (Cycle Log row written by `transition_task`). This is the single fix for **B2** (frozen `Created` tasks) and **D1** (empty My Tasks).

- [ ] **A3 — `api/tasks.py: update_task(task_name, **fields)`**
  Explicit allowlist: `subject, description, planned_date, planned_start, planned_end, exp_end_date, task_type, context_module, context_doctype, context_record`. Reject anything else with `frappe.throw`. **Never** accept `cycle_status`, `bounce_count`, `last_rejection_*`, `needs_clarification`.

- [ ] **A4 — `api/tasks.py: set_checklist(task_name, items)` + `toggle_checklist_item(task_name, row_name, is_complete)`**
  `items` is an ordered list of `{label, is_complete}`. Replaces the child table. `toggle_checklist_item` updates one row by its child `name`. Fixes **B5**.

- [ ] **A5 — `api/tasks.py: get_task_detail(task_name)`**
  One payload: task fields + `checklist` rows + `cycle_log` (reuse `boards.get_cycle_log`) + `assignees` (from open ToDos) + `attachments` (File where `attached_to_doctype="Task"`) + `comments` (Comment where `comment_type="Comment"`). Permission: Task read for internal users; for a portal user, verify the task's Project belongs to the Customer linked to their Contact. Fixes **B6** and removes the client shell's dependency on `useDoc({doctype:'Task'})` (**B7**).

- [ ] **A6 — `api/tasks.py: create_project(...)` + `create_client(...)`**
  `create_project(project_name, customer, project_owner, delivery_stage="Onboarding")`, `create_client(customer_name, short_name=None, contact_email=None)` — the latter also creates the `Contact` + `Contact Email` + `Dynamic Link` so `session.get_role()` can resolve the customer for the portal user. Both gated on `frappe.db.exists("Employee", {"user_id": frappe.session.user})`.

- [ ] **A7 — `lifecycle.py`: extend `ADJACENCY`** (fixes **B4**)
  ```python
  ADJACENCY = {
      "Created": ["Assigned"],
      "Assigned": ["In Progress"],
      "In Progress": ["Submitted for Review"],
      "Submitted for Review": ["Owner Review"],
      "Owner Review": ["UAT Queued", "Owner Rejected"],
      "UAT Queued": ["Client Review"],
      "Client Review": ["Client Approved", "Client Rejected"],
      "Client Rejected": ["In Progress"],
      "Client Approved": ["Closed"],
  }
  ```
  `Client Rejected` mirrors the `Owner Rejected` behaviour: increment `bounce_count`, set `last_rejection_reason`/`last_rejection_by`, set `needs_clarification` at `>= 2`, cascade to `In Progress`, and write both Cycle Log rows.

- [ ] **A8 — `lifecycle.py`: owner-only guard** (fixes **D2**)
  For `to_status in ("UAT Queued", "Owner Rejected")`, require `frappe.session.user == task.project_owner` or `"System Manager" in frappe.get_roles()`. Delete the deferred-gap comment at `lifecycle.py:31-33` once done.

- [ ] **A9 — `uat.py`: make the client decision actually move the task** (fixes **B3**, **D3**)
  After saving the queue row, call `transition_task(entry.task, "Client Review")` if needed then `"Client Approved"` / `"Client Rejected"`, with `actor_role="Client"` on the log rows (add an `actor_role` override parameter to `_log_transition`). Replace the Customer-read permission check with: the caller must have a `Contact` linked to `entry.customer` **or** be a System Manager.

- [ ] **A10 — Permissions foundation** (fixes **B7**, **B8**)
  Implement `has_permission` and `permission_query_conditions` in `hooks.py` for `Task`, `Project` and `Client UAT Queue`, scoped by the caller's Customer contact (internal users pass through). Add real permission rows to `client_uat_queue.json` and `task_cycle_log.json` (System Manager full; Projects User read/write; Customer read where scoped). Then `bench --site project.localhost migrate`.

- [ ] **A11 — `session.py`: add `get_session_user()`**
  Returns `{user, full_name, user_image, is_internal, customer, customer_short_name, roles}` — one call the shell can use for the sidebar identity and the client badge. No doctype permission dependency on `User` (this bench grants `User` read to System Manager only — see the note in `ProfileSettings.vue`).

- [ ] **A12 — Tests** — `tests/test_api_tasks.py`: creation, assignment side-effects (ToDo + transition + log), checklist round-trip, `update_task` allowlist rejection, `get_task_detail` payload shape, permission denial for each endpoint. Extend `test_lifecycle.py` across the six new adjacency edges and the owner-only guard. Extend `test_uat.py` for task-moves-on-client-decision.

### Frontend

- [ ] **A13 — `QuickAddRow.vue`** — inline "+ Add task" at the foot of every `KanbanColumn` and the top of MyTasks / MyDay. Collapsed it is a dashed row; expanded it is subject `TextInput` (required) + assignee `Autocomplete` + `DatePicker`. Enter creates and clears, Shift+Enter creates and keeps open, Esc collapses. Calls `quick_add_task`, emits `created` so the parent refetches.

- [ ] **A14 — `NewTaskDialog.vue`** — full form (subject, description `TextEditor`, project, assignee, task type, planned date/start/end, context module/doctype/record, checklist builder). Opened from the page header and from the `c` shortcut.

- [ ] **A15 — `NewProjectDialog.vue` + `NewClientDialog.vue`** — opened from the Clients and Pipeline page headers.

- [ ] **A16 — "Assign" action on unassigned cards** — so a `Created` task is never a dead end. Calls `assign_task`.

**Exit criteria:** on a fresh site with zero Desk visits — create a client, create a project, create a task, assign it, start it, submit it, approve as owner, approve as client, close it — each step visible on the board and in the task's cycle timeline.

---

## Phase B — One design system, applied to all nine screens

Fixes F1–F9, F11–F13, F15–F16. This is what stops it reading as a wireframe.

**Files**
- Create: `frontend/src/design/status.js`, `frontend/src/design/dates.js`
- Create: `frontend/src/components/PageHeader.vue`, `EmptyState.vue`, `ErrorState.vue`, `SkeletonCard.vue`, `SkeletonList.vue`, `UserMenu.vue`, `StatusBadge.vue`, `DueChip.vue`
- Rewrite: `frontend/src/components/TaskCard.vue`, `KanbanColumn.vue`
- Modify: all nine pages, both layouts, `main.js`

- [ ] **B1 — `design/status.js`** — the single source of truth: each of the 11 `cycle_status` values → `{ label, group, dot, badgeTheme, order }`. Derive `CYCLE_STATUS_GROUPS` from it so `utils/kanban.js` stops duplicating the grouping. No component hardcodes `theme="gray"` again (fixes **F2**).

- [ ] **B2 — `design/dates.js`** — one `dueChip(date)` returning `{ label, tone }` for overdue / today / tomorrow / soon / none. Used by card, list and drawer so lateness is encoded identically (part of **F3**).

- [ ] **B3 — `PageHeader.vue`** — title, live count + subtitle, view switch (`TabButtons`), filter-row slot, sort control, primary-action slot. Adopt in all nine pages. Single biggest fix for **F1**.

- [ ] **B4 — `EmptyState.vue` + `ErrorState.vue`** — empty = icon + headline + one line of cause + CTA; error = message + Retry. Replace all five bare-sentence empties; add the missing `.error` branch to every page (fixes **F5**, **F6**).

- [ ] **B5 — Skeletons + explicit states** — switch every page from `data || []` to explicit `loading / error / empty / ready`. No more false "No tasks yet" flash (fixes **F4**).

- [ ] **B6 — `TaskCard.vue` v2** — status dot + exact status label; 2-line clamped subject; meta row (project · delivery stage, task type, due chip); footer row (assignee `Avatar`, `3/7` checklist count + mini `Progress`, comment/file counts, bounce badge whose `Tooltip` carries `last_rejection_reason`, `needs_clarification` chip). Fixes **F3**.

- [ ] **B7 — Board layout** — fixed-height flex region under a sticky `PageHeader`; horizontal scroll on the column strip, vertical scroll per column (fixes **F8**).

- [ ] **B8 — Drag guidance** — on `@start`, compute legal targets with `resolveDragMove` and highlight them; dim illegal columns. Keep the revert toast as a fallback (fixes **F9**).

- [ ] **B9 — Shell identity** — `UserMenu.vue` from `get_session_user` (name, avatar, Settings, theme toggle, Logout) replacing the hardcoded `label="U"` (fixes **F11**). `ClientLayout` gains the customer `short_name` badge + user menu its own spec asked for (fixes **F12**).

- [ ] **B10 — Replace the raw `<select>`** in `Clients.vue` with `Autocomplete` over a searchable, paged customer list (fixes **F13**, **D7**).

- [ ] **B11 — Responsive** — under 768px the board collapses to one column with a group tab bar; client shell built mobile-first (fixes **F15**).

- [ ] **B12 — Theme** — toggle persisted in `localStorage`, honouring `prefers-color-scheme` on first load (fixes **F16**).

- [ ] **B13 — Delete the placeholder** — remove "Streak tracking coming in a later phase." from `Home.vue`. Replace with real tiles or nothing (fixes **F7**).

**Exit criteria:** all nine pages carry a header, loading state, error state and designed empty state. No `theme="gray"` status badge remains anywhere. The board scrolls in its columns, not its page. Light and dark both legible. Usable at 400px.

---

## Phase C — Task Detail Drawer

Fixes F10; makes B5/B6 visible.

**Files**
- Create: `frontend/src/components/TaskDrawer/TaskDrawer.vue`, `OverviewTab.vue`, `ChecklistTab.vue`, `ActivityTab.vue`, `FilesTab.vue`, `CycleTimeline.vue`, `TransitionBar.vue`
- Delete: `frontend/src/components/TaskDetailDialog.vue`
- Modify: `router.js`, `TaskCard.vue`, `OwnerQueue.vue`, `ClientUAT.vue`

- [ ] **C1 — URL-synced slide-over** at `?task=TASK-0001` on every board route, per spec §5: deep-linkable, closed by browser Back, board stays mounted underneath.
- [ ] **C2 — `TransitionBar.vue`** — renders only transitions legal from the current status for the current role, derived from the same adjacency data the backend enforces. Never offer a move that will throw.
- [ ] **C3 — Overview tab** — inline-editable fields through `update_task`; context record as a chip that greys out with a `Tooltip` when the linked doc isn't visible to this user (spec §8).
- [ ] **C4 — Checklist tab** — add / check / reorder / delete via `set_checklist` + `toggle_checklist_item`; `CircularProgressBar`; count propagates to the card.
- [ ] **C5 — Activity tab** — `CycleTimeline` from `get_cycle_log` interleaved with comments via `TextEditor`.
- [ ] **C6 — Files tab** — `FileUploader` against the standard File doctype; count on the card.
- [ ] **C7 — Rejection with mandatory reason** available in the drawer as well as Owner Queue.

**Exit criteria:** a task can be read, edited, checklisted, discussed, attached to, transitioned and rejected entirely from the drawer. A pasted `?task=` URL opens straight to it. Back closes it.

---

## Phase D — Views, filters, realtime, remaining screens

Fixes D4, D5, D6, F14, F17, F18. Additive — the beta is usable without it.

- [ ] **D1 — Board API params** — `filters`, `order_by`, `limit`, `offset` on every read endpoint in `api/boards.py`, plus `get_board_meta()` returning the filter bar's option lists (fixes **D4**).
- [ ] **D2 — Realtime** — `frappe.publish_realtime("ob_task_updated", {...})` on every task write; SPA subscribes and patches the board in place (fixes **D6**).
- [ ] **D3 — `set_delivery_stage(project, stage)`** so Pipeline can be dragged.
- [ ] **D4 — Group-by switcher** — status group / assignee / project / due date / task type.
- [ ] **D5 — Filter bar** — assignee, project, customer, task type, due window, `bounce_count > 0`, `needs_clarification`. Saved views in `localStorage`.
- [ ] **D6 — List view** via `ListView`; **Calendar view** for My Day via `Calendar` with drag-to-schedule calling the existing `reschedule_task`, and recompute "today" on window focus and at midnight (fixes **D5** staleness).
- [ ] **D7 — `CommandPalette`** on Ctrl+K: jump to task / project / client, plus create actions (fixes **F14**).
- [ ] **D8 — Pipeline v2** — horizontal stage board, drag across `delivery_stage`, per-stage counts, customer + owner on each card, task rollup (fixes **F17**).
- [ ] **D9 — Standup v2** — grouped by reason (bounced / overdue / blocked / needs clarification), with date and owner on every row (fixes **F18**).
- [ ] **D10 — Home v2** — real stat tiles with sparkline + blocked-and-bounced radar.

**Exit criteria:** any board can be grouped and filtered four ways and the view survives a reload. Two browsers on the same board stay in sync. Pipeline stages change by drag. Nothing in the app says "coming later".

---

## Housekeeping (do it during Phase B)

- [ ] **H1 — Stop hand-pinning the bundle hash.** `www/ob-projects.html` hardcodes `index-CNf9GsEy.js`, so every UI commit drags a rebuilt bundle with it (F19). Either let the frappe-ui vite plugin template that file, or gitignore `ob_projects/public/frontend/assets` and build on deploy.

---

## Implementation notes (2026-09-14)

All four phases shipped in one pass. Backend 71/71 tests on `project-test.localhost` (46 before); `yarn build` clean; HTTP smoke test drove the full Phase A exit loop on `project.localhost` as Administrator. Where the build deviates from the plan above:

- **A10 permissions:** no `has_permission` / `permission_query_conditions` hooks. Frappe's hooks can only deny, never grant, and portal clients hold no Task role — and a Task query hook would change ERPNext Desk for everyone. Client access is instead scoped explicitly in `ob_projects/api/access.py` and used by every endpoint the client shell calls. Role rows added to both doctypes (B8) as planned.
- **Owner guard (A8):** `UAT Queued`, `Owner Rejected` and `Closed` require project owner or System Manager. `Client Review/Approved/Rejected` are refused by `transition_task` entirely; they only happen through `respond_to_uat`, which calls the permission-free `apply_transition`.
- **Implicit hops:** `UAT Queued → Client Review` is taken automatically on a client decision, mirroring the existing `Submitted for Review → Owner Review` hop. Both are logged.
- **Closing:** `Closed` also sets ERPNext `status = Completed`. ERPNext then closes the task's ToDo (`Task.unassign_todo`), so closed work leaves My Tasks by design; it stays visible on the client board and Pipeline rollups.
- **D6 My Day:** custom hour timeline (drag to schedule + a time menu for keyboard users) instead of frappe-ui `Calendar`, whose edit mode opens its own generic new-event modal on every cell click.
- **D6 List view:** own sortable table instead of frappe-ui `ListView`, for per-cell rendering (status dot, due chip, avatar).
- **Data layer:** `src/api.js` + `src/composables/useQuery.js` replace per-page `useCall`. Still `/api/v2/method/…`, reads `data`; adds explicit `loading/error/ready` status and keeps last data during refetch.
- **Realtime (D2):** `doc_events` on Task/ToDo/Comment/File/Project publish `ob_task_updated` / `ob_project_updated`. Frappe only joins System Users to the site room, so the client shell refreshes on window focus instead.
- **H1:** not needed. The frappe-ui vite plugin already copies the built `index.html` into `www/` on every build, and neither it nor `public/frontend` is tracked.
- **Not built:** multiple assignees per task (single assignee, like the existing ToDo-driven boards); task resize on the timeline; client file downloads (Files tab is internal-only because files are uploaded private).
