# OB Projects — UI/UX Design Spec

Date: 2026-09-13
Status: approved for planning
Source PRD: "OneBook Task & Timesheet App — Build Spec (v4)"

## 1. Scope of this spec

This spec covers the **frontend architecture and screen/navigation plan**
only. Backend data model (custom fields, new doctypes, lifecycle engine,
API endpoints) is fully specified in the source PRD and is not repeated
here except where it constrains the UI.

## 2. Stack & hosting

- Vue 3 + Frappe UI component library.
- Standalone SPA in `ob_projects/frontend/` (Vite build), same pattern as
  Frappe CRM / Helpdesk — not embedded in Desk.
- Served at its own route (e.g. `/ob-projects`) via a Frappe www page
  wrapper that mounts the built SPA.
- One codebase, one build. Role is resolved client-side after login and
  determines which shell renders (see below) — no separate app/build for
  the client portal.

## 3. Roles & shells

Two shells, decided by a router guard on app boot (Employee record present
→ internal shell; Website User / no Employee record → client shell):

### Internal shell
Persistent left sidebar, always shows all items (no dynamic hide/show —
empty states handle "nothing here for you"):

- Home (default landing)
- My Day
- My Tasks (`TaskBoardResource`)
- Clients (`TaskBoardClient`, picks a customer first)
- Owner Queue (`OwnerReviewQueue`)
- Pipeline (`DeliveryPipeline`)
- Standup (`StandupRadar`)

`project_owner` has no dedicated Role (per PRD, it's a plain Link(User)),
so nav visibility is never permission-gated — it's a static list for every
internal user.

### Client shell
No sidebar. Slim top bar with customer badge (`short_name`) + user menu,
two tabs only:

- My Tasks (`TaskBoardClient`, pre-filtered to their Customer, read-mostly)
- UAT Approvals (`ClientUATPortal`)

Deliberately minimal — the PRD's "client portal too bare" complaint is
addressed by making the *existing* screens good, not by giving clients
the full internal app surface.

## 4. Kanban column grouping

`cycle_status` has 10 values. Boards default to 5 grouped columns, with a
per-user toggle to expand to all 10 (view preference stored client-side,
not a new doctype field):

| Group column | cycle_status values |
|---|---|
| To Do | Created, Assigned |
| In Progress | In Progress, Owner Rejected, Client Rejected (bounced badge shown) |
| In Review | Submitted for Review, Owner Review |
| Client | UAT Queued, Client Review |
| Done | Client Approved, Closed |

Card always shows the exact `cycle_status` as a sub-label + color dot
regardless of grouping level.

## 5. Task detail

`TaskDetailDrawer.vue` — slide-over from the right, but URL-synced (e.g.
`?task=TASK-0001` while the board stays mounted underneath). Deep-linkable,
browser back closes the drawer. Drawer sections match PRD section 6:
Checklist, Attachments, Communication thread (live via socketio),
Cycle Timeline, Summary, Context tag chip.

## 6. Screen inventory

| Screen | Shell | Backend source |
|---|---|---|
| Home | Internal | `get_home_summary` |
| My Day | Internal | `get_my_day`, `schedule_task`/`reschedule_task` |
| TaskBoardResource | Internal | `get_resource_board` |
| TaskBoardClient (internal view) | Internal | `get_client_board` |
| OwnerReviewQueue | Internal | `get_owner_queue`, `transition_task` |
| DeliveryPipeline | Internal | project `delivery_stage` rollup (new light aggregation, not yet in PRD endpoint list — flag for backend during planning) |
| StandupRadar | Internal | `get_standup_radar` |
| TaskBoardClient (client view) | Client | `get_client_board` (scoped) |
| ClientUATPortal | Client | `get_uat_queue`, `transition_task` (client_decision only) |

## 7. Shared components

`TaskCard`, `QuickAddRow`, `TaskDetailDrawer`, `KanbanColumn`, `MyDayColumn`
(vue-cal), `CycleTimeline`, `StreakWidget`, `WeeklyHeatmap` — per PRD
section 9, used across both shells wherever applicable (client shell only
pulls in `TaskCard`/`KanbanColumn`/`TaskDetailDrawer`, no streak/gamification
components).

## 8. Error handling / edge states

- Rejection reason is enforced server-side by `transition_task` (400 if
  missing) — frontend also requires it in the UI (modal/inline field) so
  the error case should rarely be hit, but the drawer must surface the
  API error message if it is.
- Empty states required for: Owner Queue (nothing to review), My Day (no
  tasks scheduled today), Standup Radar (no bounced tasks), Home (no
  streak yet / first day).
- `context_record` chip: if the linked record isn't visible to the current
  user (permission-scoped), render the chip disabled/greyed with a tooltip
  rather than a broken link.

## 9. Testing approach

- Backend: Frappe test framework (`bench run-tests`) for lifecycle engine,
  API endpoints, permission scoping — per existing `frappe-app-dev`
  conventions.
- Frontend: component-level tests for lifecycle-sensitive components
  (QuickAddRow keyboard flow, TaskDetailDrawer rejection-reason gate);
  manual verification in-browser for board layouts and drag/drop, per
  project convention of testing UI changes live before calling them done.

## 10. Open items to resolve during phase planning

- `DeliveryPipeline` has no dedicated read API in the PRD's endpoint list
  — needs a small new whitelisted method (`get_delivery_pipeline` or
  similar) added to the backend task list.
- Streak "daily goal met" threshold storage location (User Streak record
  vs new settings doctype) — PRD leaves this open, needs a decision before
  Phase 9 (streak engine) is planned in detail.
