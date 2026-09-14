# OB Projects

Task and delivery management for ERPNext implementation teams, built on Frappe with a Vue 3 + [frappe-ui](https://github.com/frappe/frappe-ui) single-page app.

Your team plans and ships client work on Planner-style boards. Clients review finished work in their own portal and approve it, or send it back, without ever touching Desk.

## Features

**Tasks and boards**
- Kanban boards grouped by status, assignee, project, due date, priority, size or task type, plus a sortable list view.
- Quick add from any column, or a full **New task** dialog with a checklist.
- Several assignees per task, ERPNext priority (Low / Medium / High / Urgent), configurable task sizes (e.g. XS 15 min … XL 4+ hours) and task types.
- Rich-text descriptions and comments: Markdown shortcuts (`1.`, `-`, `**bold**`) and pasted Markdown become formatted text.
- A side panel for every task (`?task=TASK-…` in the URL). It holds editable fields, a checklist, activity and comments, files, workflow actions, and a **⋯** menu (copy link, delete).
- **Needs clarification** flag with a question and answer. It is also raised automatically when a task is sent back twice.

**Delivery workflow**
- `Created → Assigned → In Progress → Submitted for Review → Owner Review → UAT Queued → Client Review → Client Approved → Closed`, with send-backs from owner review and client review returning the task to *In Progress*.
- Only the project owner (or a System Manager) can approve, send back or close. Client decisions only come from the client.
- Every move is recorded in the Task Cycle Log.

**Team view** (`/team`)
- Everyone's day on a horizontal timeline: booked blocks, free slots, double-booking warnings and a "now" line. There is also a week view of hours booked against capacity.
- Drag tasks between people and times, or from the backlog of unassigned and unscheduled work.

**Client portal**
- Clients log in to `/ob-projects`, see only their own projects' tasks, and approve work or request changes under **Approvals**.
- Managers invite client contacts from **Clients → Client access**. A System Manager can create a set-password link when the site can't send email.

**Also**
- Home, My Day (hour timeline), Review queue, Pipeline (drag projects between delivery stages) and Standup screens.
- Notifications through Frappe's Notification Log: review requests, send-backs, client decisions, closures, comments, clarifications, and a morning digest. They appear live in the app, and in the bell and by email per each person's notification settings.
- Search (Ctrl/Cmd+K) across tasks, projects and clients.
- Settings page: profile, notifications, task sizes, task types, working hours and the digest.
- Dark mode and a mobile layout.

## Who can do what

| Person | How the app recognises them | Can |
|---|---|---|
| Team member | Has an **Employee** record, or is a System Manager | Use the full app: create, edit, assign, move tasks |
| Project owner | `Project Owner` on the project | Approve, send back and close that project's tasks |
| Manager | **Projects Manager** or **System Manager** role | Change workspace settings (sizes, types, working hours) |
| Client | Website user whose **Contact** is linked to the **Customer** | See their tasks, comment, approve or request changes |

Tasks can be deleted by the project owner, a System Manager, or the person who created the task. The task's review history, UAT entries, assignments, comments and notifications are removed with it.

## Requirements

- Frappe Framework v16 and ERPNext
- Node.js 18+ and Yarn, to build the frontend

## Installation

```bash
cd $PATH_TO_YOUR_BENCH
bench get-app $URL_OF_THIS_REPO --branch main
bench --site your-site install-app ob_projects
bench --site your-site migrate

cd apps/ob_projects/frontend
yarn install
yarn build
```

Then open `https://your-site/ob-projects`.

Install and migrate set up everything the app needs:
- custom fields on Task, Project and Customer
- the Task Size and OB Projects Settings doctypes
- default task types and sizes
- the "Task Update" notification type

The build writes the bundle to `ob_projects/public/frontend` and the page to `ob_projects/www/ob-projects.html`. Both are git-ignored, so run `yarn build` on every deploy.

## Development

```bash
cd apps/ob_projects/frontend
yarn dev        # Vite dev server; API calls are proxied to your bench
```

| Path | What lives there |
|---|---|
| `ob_projects/api/` | Whitelisted APIs: `tasks`, `boards`, `lifecycle`, `team`, `uat`, `projects`, `client_access`, `notifications`, `settings`, `meta`, `session` |
| `ob_projects/api/access.py` | Who counts as a team member or client, and what each may read |
| `ob_projects/api/concurrency.py` | `@retry_on_conflict` for task writes (see pitfalls below) |
| `ob_projects/notifications.py` | Notification producers and the morning digest |
| `ob_projects/custom_fields.py`, `setup_defaults.py` | Custom fields and default records |
| `frontend/src/pages/` | One component per screen |
| `frontend/src/components/` | Board, task panel, team view, create dialogs, settings, shared UI |
| `frontend/src/design/` | Status colours, dates, priority, grouping and scheduling helpers |
| `frontend/src/api.js` | API client, plus `callForTask` to send one task's writes in order |

Frontend calls use `/api/v2/method/<dotted.path>` and read `data` from the response.

## Tests

Run the backend suite on a separate test site, never on your working site:

```bash
bench --site your-test-site set-config allow_tests true
bench --site your-test-site run-tests --app ob_projects
```

## Background jobs and realtime

- **Morning digest:** 08:00, Monday to Saturday (can be switched off in Settings).
- **Notifications:** created by the Frappe background worker, so a worker must be running.
- **Live board updates:** go through Frappe's socket.io server. Without it, boards still refresh after your own changes and when you return to the tab.

## Pitfalls worth knowing

- **Write conflicts.** MariaDB 11.8 with `innodb_snapshot_isolation=ON` makes overlapping saves to the same task fail with error 1020 instead of waiting. Task-writing endpoints use `@retry_on_conflict`, and the frontend sends each task's writes one at a time. Don't nest decorated functions.
- **frappe-ui 0.1.278:**
  - `toast` is an object (`toast.create`), not a function. Use `showToast` from `src/utils/toast.js`.
  - `Button` and `Dropdown` string icons come from Feather unless prefixed `lucide-` (e.g. `lucide-ellipsis`).
  - Picker and menu popups render at body level with no z-index. `src/index.css` lifts them above the side panels.
  - Picker and editor-toolbar buttons have no `type`. Inside a `<form>` with a submit handler they submit it, so dialogs only save from their own buttons.
  - `Autocomplete` with `multiple` needs option objects as its value.

## Contributing

This app uses `pre-commit` for code formatting and linting. Please [install pre-commit](https://pre-commit.com/#installation) and enable it for this repository:

```bash
cd apps/ob_projects
pre-commit install
```

Pre-commit is configured to use the following tools for checking and formatting your code:

- ruff
- eslint
- prettier
- pyupgrade

## License

MIT
