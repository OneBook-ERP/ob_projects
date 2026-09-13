# OB Projects — Phase 2: Full Data Wiring Design Spec

Date: 2026-09-13
Status: approved for planning
Source PRD: "OneBook Task & Timesheet App — Build Spec (v4)", section 11 phases 2, 4, 5, 6 (backend portions), collapsed into one phase per user direction — see section 8 below.
Builds on: `docs/superpowers/specs/2026-09-13-ob-projects-ui-design.md` (screen/nav design), Phase 1 (`docs/superpowers/plans/2026-09-13-phase1-data-model-and-read-apis.md`, data model + 5 read APIs), Phase 0 (`docs/superpowers/plans/2026-09-13-phase0-frontend-scaffold.md`, frontend shell).

## 1. Scope

Wire all 9 scaffolded screens to real data. This requires 6 new backend pieces (one lifecycle engine, four new read/aggregation APIs, one minimal write endpoint) plus the frontend data-binding for every page. Explicitly NOT in scope: the `User Streak` doctype and gamification engine (PRD Phase 9 — nothing in this phase depends on it, and Home's streak section is a disclosed placeholder), the full Client-Review portion of the lifecycle engine (Client Rejected → Owner Review-or-In-Progress routing — PRD Phase 3's concern), `Task Detail Drawer` / checklist / attachments / comments (PRD Phase 8), and `quick_add_task` (PRD Phase 8).

## 2. Lifecycle engine — `transition_task`

Covers only the team-member/owner portion of the PRD's state machine (section 3):

```
Created → Assigned → In Progress → Submitted for Review → Owner Review
  → pass → UAT Queued
  → fail → Owner Rejected → (auto-resolves to) In Progress
```

`Client Review`, `Client Rejected`, `Client Approved`, `Closed` are reachable as *data values* (e.g. via `respond_to_uat` below) but `transition_task` does not validate or drive transitions among them yet — that's Phase 3.

**Signature:** `transition_task(task_name, to_status, reason=None)`, whitelisted (POST).

**Behavior:**
- Validate `to_status` is a legal next state from the task's current `cycle_status` per the adjacency map above. Illegal transition → `frappe.throw`.
- Rejection (`to_status == "Owner Rejected"`): `reason` is mandatory (`frappe.throw` if missing, enforced server-side per PRD section 10, not just in the UI). Increment `Task.bounce_count`, set `last_rejection_reason`, `last_rejection_by = frappe.session.user`, set `needs_clarification = 1` if `bounce_count >= 2`. Log the transition, then immediately cascade: set `Task.cycle_status = "In Progress"` and write a second `Task Cycle Log` row for `Owner Rejected → In Progress` (actor: system, actor_role unchanged) so the log shows both the rejection event and the resulting resting state.
- Non-rejection: update `Task.cycle_status = to_status`, write one `Task Cycle Log` row (`from_status` = task's prior status, `to_status`, `actor = frappe.session.user`, `actor_role` inferred: `"Project Owner"` if `frappe.session.user == task.project_owner`, else `"Team Member"`, `reason` = whatever was passed, `timestamp = now`).
- Permission: caller must have write permission on the Task (`frappe.has_permission("Task", "write", task_name)`) — transitioning a task's status is a write action, not a read, so this reuses Frappe's standard doc-level permission rather than a bespoke check like the read APIs use.

## 3. New read/aggregation APIs

All in `ob_projects/api/boards.py` (same file as Phase 1's 5 functions) unless noted, all whitelisted, all with a permission check consistent with Phase 1's established pattern (self-or-System-Manager where scoped by user, `has_permission` where scoped by a document).

- **`get_home_summary(user=None)`** → `user = user or frappe.session.user`, self-or-System-Manager check. Returns `{"due_today": int, "overdue": int, "completed_today": int, "completion_pct": float}` computed from `Task` where `planned_date` and `cycle_status`. No streak/heatmap fields — frontend shows a placeholder for that section.
- **`get_my_day(date)`** → tasks with `planned_date = date` assigned to `frappe.session.user` (via `ToDo`, same mechanism as `get_resource_board`). Returns `name, subject, project, cycle_status, planned_start, planned_end`.
- **`schedule_task(task_name, planned_start, planned_end)`** (POST) → sets the two fields and `planned_date` (derived from `planned_start`'s date) on the Task. Permission: write permission on the Task.
- **`reschedule_task(task_name, planned_start, planned_end)`** (POST) → same as above, separate name per PRD's API table (identical body, kept as two names for API-table fidelity — thin wrapper, not duplicated logic).
- **`get_delivery_pipeline()`** → no params (internal-only screen, not customer-scoped). Returns Projects grouped by `delivery_stage`: `{"Onboarding": [...], "Kickoff": [...], ...}`, each project entry `{name, project_name, customer, delivery_stage}`. Permission: caller must have read permission on `Project` (doctype-level check via `frappe.has_permission("Project", "read")`, no specific doc since this is an unscoped list).
- **`get_standup_radar(user=None, date=None)`** → `user` defaults to session user, self-or-System-Manager check; `date` defaults to today. Returns tasks for that user with `planned_date <= date` and `cycle_status not in ("Closed", "Client Approved")`, ordered `bounce_count desc` (bounced tasks surface first, matching PRD's "bounce-sorted daily task list").
- **`respond_to_uat(name, client_decision, client_comment=None)`** (POST) → loads the `Client UAT Queue` doc by `name`, sets `client_decision`, `client_comment`, `approved_by = frappe.session.user`, `approved_on = now`, saves. Permission: `frappe.has_permission("Customer", "read", <the queue row's customer>)` (same pattern as `get_uat_queue`). Validates `client_decision in ("Approved", "Rejected")`.

## 4. Frontend wiring

Every page below replaces its "Coming soon." placeholder body with real data via `frappe-ui`'s `useCall`/`useList`. No new shared layout changes. New shared components: `TaskCard.vue` (title, cycle_status chip, bounce badge if `bounce_count > 0`), `KanbanColumn.vue` (title + list of `TaskCard`s), both per the original UI design spec section 7/9.

| Page | Data source | Notes |
|---|---|---|
| Home.vue | `get_home_summary` | Streak/heatmap section: static "Streak tracking coming in a later phase" placeholder, not wired |
| MyDay.vue | `get_my_day` | Simple list (not a calendar widget — `vue-cal` integration is explicitly out of scope, PRD Phase 5's calendar-*column* UI is a bigger lift than this phase's budget) |
| MyTasks.vue | `get_resource_board` | Kanban, 5 grouped columns per the original UI spec's column-grouping decision (To Do / In Progress / In Review / Client / Done) |
| Clients.vue | `get_client_board` | Same Kanban grouping; needs a customer picker first (a simple `<select>` of Customers the user can see — no new API, just `useList` on core `Customer` doctype) |
| OwnerQueue.vue | `get_owner_queue` + `transition_task` | Approve button → `transition_task(name, "UAT Queued")`; Reject button opens a small inline reason field, required before calling `transition_task(name, "Owner Rejected", reason)` |
| Pipeline.vue | `get_delivery_pipeline` | Grouped list/board by `delivery_stage`, read-only this phase |
| Standup.vue | `get_standup_radar` | Read-only list, bounce-sorted |
| ClientTasks.vue | `get_client_board` | Called with the logged-in client's own customer (derived server-side or passed from a small addition to `get_role()`/a new lightweight session lookup — see Open Item below) |
| ClientUAT.vue | `get_uat_queue` + `respond_to_uat` | Approve/Reject buttons per row |

**Open item to resolve during planning:** `ClientTasks.vue` needs to know its own customer to call `get_client_board(customer=...)`. `ob_projects.api.session.get_role()` (from Phase 0) only returns `is_internal`. This phase's plan should decide: extend `get_role()` to also return the caller's Customer (if any, via a `Contact`/`Customer` link on the Website User), or add one new lightweight endpoint. Resolve this as a task-level decision in the plan, not here — it's a small, contained addition either way.

## 5. Testing

Same convention as Phase 1: `frappe.tests.IntegrationTestCase`, real inserts, `IGNORE_TEST_RECORD_DEPENDENCIES` where a linked doctype's fixture chain is a problem, permission-denial tests for every function that scopes by a document or user. Frontend: no new test framework (consistent with Phase 0) — verification is real API calls against the dev site plus a live browser check per screen before the phase is called done.

## 6. Known carried-forward issue

Phase 1's final review parked a test-infrastructure gap (ambient ERPNext Company dependency in a few tests, documented fix not yet applied). Not blocking this phase; can be picked up independently.

## 7. Self-review

- **Placeholder scan:** none beyond the two explicitly-disclosed, intentional deferrals (Home streak section, MyDay calendar widget) — both stated as deferrals, not left ambiguous.
- **Internal consistency:** `schedule_task`/`reschedule_task` are named separately per the PRD's own API table (section 8) despite identical bodies — this is PRD fidelity, not an accidental duplication; flagged explicitly above so the plan doesn't "simplify" it into one function and drift from the spec.
- **Scope check:** six backend additions plus nine page wirings is large for one plan — call this out explicitly to the plan writer: this may warrant splitting into "backend" and "frontend" plans again (as Phase 0/1 ran concurrently), rather than one combined plan, given how well that pattern worked last time.
- **Ambiguity check:** `get_delivery_pipeline`'s permission model (doctype-level `has_permission("Project", "read")` with no specific doc) is a genuinely different shape from every other function in this codebase so far (all of which check a specific document) — made explicit here rather than left for the plan to improvise.
