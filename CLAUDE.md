# Working in this repo

OB Projects is a Frappe app with a Vue 3 single-page frontend. The backend is
thin: whitelisted APIs over ERPNext's own Task, Project, Customer, Timesheet and
ToDo, plus a handful of doctypes of its own. Almost every decision below exists
because something in that stack behaves in a way you would not guess.

## The shape of it

| Layer | Where | Notes |
|---|---|---|
| APIs | `ob_projects/api/*.py` | One module per area, all `@frappe.whitelist()`. The frontend calls nothing else. |
| Doctypes | `ob_projects/ob_projects/doctype/` | `OB Time Entry` (a block), `Task Size`, `Task Checklist Item`, `Task Cycle Log`, `Client UAT Queue`, `OB Saved View`, `OB Project Module`, `OB Team`, `OB Streak Milestone`, `OB Week Plan` (one person's week: goals, with or without tasks under them, frozen when planned), `OB Project Blocker` (a hold-up raised by hand; the rest are read from the work), `OB Project Page` (a project's knowledge: pages nested under pages), `OB Git Commit` (one commit, named by its sha; finds its task by the task ID or the issue's `#number` in its message), `OB GitHub Issue` (the issue a coding task opened; see `api/github_issues.py`), `OB GitHub Settings` (single: the site's own GitHub App), `OB Projects Settings` (single) |
| Custom fields | `ob_projects/custom_fields.py` | Everything the app adds to Task, Project and Customer. Applied by `install.py` on install **and** on every migrate. |
| Defaults | `ob_projects/setup_defaults.py` | Task types, sizes, modules, activity mapping, the Desk workspace, the overlap switches |
| Frontend | `frontend/src/` | `pages/` one per screen, `components/`, `composables/`, `design/` (pure helpers), `stores/` |

Run `bench --site <site> migrate` after touching custom fields, doctypes or
`setup_defaults.py`; `after_migrate` re-runs the installer.

## Facts that shape the code

**A task's schedule lives in blocks, not on the task.** `OB Time Entry` is one
sitting of one person's day: `user`, `from_time`, `to_time`, optional `task` and
`project`. A task has as many blocks as the work took — several in a day, across
days, one per person. `Task.planned_date`/`planned_start`/`planned_end` are kept
in sync (`blocks._sync_task_plan`) as the *earliest* block, only so the boards
can filter by day. Never write them directly; go through `api/blocks.py`.

**Two statuses, one of them ours.** `cycle_status` (custom) is the app's
lifecycle and the only one the UI reads. ERPNext's own `Task.status` is written
in exactly two places: closing a task, and ERPNext itself when a timesheet row
is marked `completed`. Both matter, because **`status = "Completed"` closes every
assignment on the task** (`close_all_assignments`), and this app reads assignees
from *open* ToDos — so a task that gets completed silently loses its people from
every board. That is why timesheet rows are only marked completed for tasks the
lifecycle has already closed.

**Assignment is ToDos.** Assignees come from `ToDo` rows with
`reference_type = "Task"` and `status = "Open"`. Anything counting "who is on
this" queries ToDo, never a field on the task.

**Splitting.** A task shared by several people can be split into a part per
person — child tasks via ERPNext's own `parent_task` tree, with the parent set
`is_group`. Parts have a short lifecycle of their own (`SHORT_ACTIONS` in
`lifecycle.py`), are never reviewed separately, and never reach the client. A
child adds itself to the parent's `depends_on`, which is why removing a part has
to unlink it first.

**Write conflicts are real.** MariaDB 11.8 with `innodb_snapshot_isolation=ON`
fails overlapping saves to one document with error 1020 instead of waiting.
Every task-writing endpoint wears `@retry_on_conflict` (`api/concurrency.py`) —
do not nest decorated functions — and the frontend serialises one task's writes
through `callForTask` in `src/api.js`.

**User Permissions filter by every Link field.** A User Permission on the User
doctype hides any task whose `project_owner` (or `last_rejection_by`, or
`clarification_requested_by`) points at someone else. Those fields set
`ignore_user_permissions: 1`. If you add another Link to User, do the same.

**Timesheet overlaps are switched off deliberately.** My Day allows overlapping
blocks, so `setup_defaults.ensure_timesheet_defaults()` turns on *Projects
Settings → Ignore User/Employee Time Overlap*. That is a site-wide ERPNext
setting; mention it if you touch it.

**Money is two rates, frozen at submit.** `api/costing.py` reads a person's
cost from their **Salary Structure Assignment** (HRMS) — the *gross* pay its
salary structure works out to (`costing.gross_pay` has HRMS evaluate it as for
a slip preview; the assignment's `base` is only Basic) ÷ the working hours of
the period it covers × the overhead multiplier — and a project's value
from its agreed hours and contract value. `submit_day` writes both onto each
Timesheet Detail row, and from there ERPNext computes `costing_amount`,
`billing_amount`, `Task.total_costing_amount` and the project's margin on its
own. Never recompute money from today's rates: rows submitted before a rate
existed legitimately carry zero.

**Teams scope, projects decide the flow.** `OB Team` is a list of people, and
everyone's work carries `ob_team` — a task inherits its project's. Opening a team card sets
the scope, which is passed to every board query as `team`. `team_filter` means
*this team or nothing*: unfiled work shows under every team, because hiding it
would make it invisible from all of them. `spread_team_to_tasks` gives a
project's existing tasks its team when the project's changes, leaving tasks that
were moved elsewhere on purpose alone. `/team` is the cards, `/team/:team`
that team's timeline, and `/team/all` everyone. What a task goes *through* is
not the team's business: `Project.engagement` is either `Client Project` (full
cycle) or `Internal` (`SHORT_FLOW` in `lifecycle.py` — start it, finish it, no
review task, no UAT). Parts of a split task use the same short flow.

**A send-back's screenshots live on the log row.** The reject dialog uploads
images attached to nothing, then `transition_task(attachments=[…])` re-homes them
onto the `Task Cycle Log` row it writes (`_keep_attachments`), which is the row
the assignee reads. Only the uploader's own unattached files can be moved, or any
`File` name could be re-homed by passing it. They are deliberately not on the
Task: a screenshot of what was wrong is evidence for that round, not a project
file.

**A streak is counted, never stored.** `api/streaks.py` works out kept days on
the fly: a day is kept when the person's timesheet for it is submitted and
nothing of theirs was overdue on it. Two things about that are approximations
worth keeping in mind — assignment is read as it stands today, because nothing
records who a task belonged to last week, and when a task was closed comes from
its `Task Cycle Log`, so a late finish stops counting from the day it was
finished. Today is deliberately excluded from every run: the home page shows what
is left to do instead. `OB Streak Milestone` holds only what a run is worth.

**Working days come from Settings.** `working_days_per_week` (six by default)
drives capacity, the People report and the divisor in the cost rate. Do not
hardcode a five-day week.

## frappe-ui 1.0, the parts that bite

- **The shell is two columns.** `layouts/InternalLayout.vue` renders `DesktopShell` with `AppRail` and `AppSidebar`. The rail holds the app switcher (logo), the four sections from `src/design/navigation.js` (My work, Team, Delivery, Reports), then new task, search, notifications, the sidebar toggle and the account menu. The sidebar shows the current section's pages, its pins, and the team scope switcher in its header. A route names its section in `meta.section`; add new pages there, not to the sidebar. Below `sm` the layout renders `MobileShell` with `MobileNav`. The shell runs with `:scroll="false"` because pages own their scrolling.
- **Settings is a dialog.** `components/Settings/AppSettings.vue` is a frappe-ui `SettingsDialog`, opened with `openSettings(tab)` from `composables/useSettings.js`. `/settings?section=<tab>` still works: a router guard opens the dialog over the current page, or over Home on a fresh load.
- **Leaving for other apps** goes through `appMenuOptions()` in `stores/apps.js` (Desk at `/desk`, then `frappe.apps.get_apps`), shown on the rail logo and in the account menu's Apps submenu, as CRM and Helpdesk do.
- **Icons are Tailwind classes.** Every icon is a literal `lucide-<name>` string, in frappe-ui props and in `Icon` (imported from frappe-ui). Tailwind only emits classes it finds in source, so a name built at runtime or stored in the database renders nothing; stored names go through `storedIcon` in `src/design/icons.js`, which also lists them. Bare Feather names no longer work anywhere.
- **Tokens are Espresso v2** (`surface-base`, `ink-red-7`, `rounded-5`, `text-sm-medium`). The codemod ran once, and `src/.tokens-v2-ink-shift` stops it running again; never re-run `tokens-v2` on this tree. Ring and border colours exist only under `outline-*`; for anything else use the variable, e.g. `ring-[color:var(--surface-base)]`.
- `toast` is sonner's. Use `showToast` from `src/utils/toast.js`.
- `Dialog` takes `title`/`size`/`position` as props and the body as its default slot; `bare` drops the chrome. `TabButtons` takes `options`. `FileUploader` takes `doctype`/`docname`/`private` directly and exposes no methods; upload pasted files with `upload` from frappe-ui.
- `Autocomplete` and `TextEditor` are gone. `Picker` wraps `Combobox`, `PeoplePicker` wraps `MultiSelect`, and `RichTextEditor` composes `Editor` + `EditorFixedMenu` + `EditorContent` from `frappe-ui/editor`.
- A dialog's backdrop and content both sit at z-50. `src/index.css` defines the whole scale (10–20 page, 30/40 panels, 60 dialogs, 100 pickers) and lifts both dialog layers together. Put new overlays on it rather than inventing a number.
- Picker and editor-toolbar buttons have no `type`, so inside a `<form>` with a submit handler they submit it. App dialogs use `@submit.prevent` with no handler and save from their own buttons.
- `theme.extend.screens` does not reach frappe-ui's plugin-provided screens; `tailwind.config.js` declares the full map, including the `2xl` this app added.

## Working habits

- **Tests run on the test site only:** `bench --site project-test.localhost run-tests --app ob_projects`. Never point them at a site with real data — they create and delete documents.
- The dev site is `project.localhost` (bench on port 8002). `bench --site project.localhost migrate` after model changes.
- The frontend must be rebuilt for changes to show: `cd frontend && yarn build`. The output is git-ignored.
- Add a test with behaviour, in the app's own voice: name the behaviour, not the function (`test_slipped_means_nothing_booked_since`).
- Comments explain *why*, especially where the reason is a quirk above. Code that reads plainly gets none.
- When an ERPNext or Frappe behaviour surprises you, read its source in `apps/frappe` or `apps/erpnext` before working around it; most of this app's bugs were guesses about that stack.

## Checking work in the browser

The app is at `http://project.localhost:8002/ob-projects`. Verify real flows by
clicking them, not only by reading the diff — several bugs here (dropdowns that
never emitted, dialogs behind panels, blocks that lost their preview) looked
perfectly correct in code.
