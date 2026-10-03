# OB Projects

Task and delivery management for ERPNext implementation teams, built on Frappe with a Vue 3 + [frappe-ui](https://github.com/frappe/frappe-ui) single-page app.

Your team plans and ships client work on Planner-style boards. Clients review finished work in their own portal and approve it, or send it back, without ever touching Desk.

## Features

**Tasks and boards**
- Kanban boards grouped by status, assignee, project, due date, priority, size or task type, plus a sortable list view.
- Quick add from any column, or a full **New task** dialog with a checklist.
- Several assignees per task, ERPNext priority (Low / Medium / High / Urgent), configurable task sizes (e.g. XS 15 min … XL 4+ hours) and task types.
- Rich-text descriptions and comments: Markdown shortcuts (`1.`, `-`, `**bold**`) and pasted Markdown become formatted text.
- **Modules** — the part of the client's system a task belongs to (Accounts, Sales, Inventory …). Filter and group boards by module, and read progress per module on the **Modules** screen. The list is yours to edit in Settings.
- A side panel for every task (`?task=TASK-…` in the URL). It holds editable fields, a checklist, activity and comments, files, workflow actions, and a **⋯** menu (copy link, delete).
- **Needs clarification** flag with a question and answer. It is also raised automatically when a task is sent back twice.

**Reviews are work too**
- When a task is submitted for review, the project owner gets their own task — "Review: …" — so the review lands in their day and its time is logged like anything else.
- It closes itself when they approve or send the work back, and each round of review gets a fresh one. A review task never asks for a review of its own. Switch it off, or set how long a review takes, in Settings → Timesheets.

**Delivery workflow**
- `Created → Assigned → In Progress → Submitted for Review → Owner Review → UAT Queued → Client Review → Client Approved → Closed`, with send-backs from owner review and client review returning the task to *In Progress*.
- Only the project owner (or a System Manager) can approve, send back or close. Client decisions only come from the client.
- Every move is recorded in the Task Cycle Log.

**Projects and the pipeline**
- A project is created with a client, an owner, a target go-live and an **estimated effort in hours** — what it was sold or planned as.
- The pipeline card shows the run rate against that estimate: hours logged of hours estimated, hours already booked on people's days but not yet submitted, and a pace read — *on pace*, *ahead*, *burning fast*, or how far over it has gone — by comparing how much of the budget has gone with how much of the work is done.

**Teams**
- A team is the people in it, and everyone can be in more than one — an implementer who also joins presales sits in both.
- Every project and task carries a team, so sales, implementation and delivery each look at their own work.
- **Teams** in the sidebar is a card per team: who is in it, the work in hand, what is overdue, what is due this week, hours booked against the week's capacity, and the team's streak. Opening a card opens that team's timeline and puts every other board on the same team; the chip in a board's header says which team it is showing and clears it. *Whole schedule* is everyone at once, which is what a single-team site and work with no team still sees.
- A team scope shows **that team's work and anything nobody has filed under a team yet**, marked *No team* in the backlog. Hiding the unfiled pool would lose it — a task with no team would be invisible from every team and nobody would pick it up. A card warns how much is still unfiled.
- A task takes its project's team, including the work already in flight when a project joins a team. A task someone moved to another team on purpose stays where it was put.
- Teams are made from the Teams page, or in **Settings → Teams**, by a Projects Manager. A team in use can't be deleted until its work moves.

**Client work and our own**
- A project is either a **client project** or **internal**. Client work runs the full cycle — review, UAT, sign-off. Internal work is started and finished: *Start work*, then *Mark done*, with no reviewer and no client step.
- An internal project needs no client, which is why it can exist at all.

**Splitting work between people**
- Three people on one task is three pieces of work with one thing to review. **Split by assignee** in the task panel gives each person a part of their own, inheriting the project, type, module, size, priority and due date.
- Parts are the work: each person schedules their part, logs time against it and closes it with **My part is done**. A part is never reviewed on its own and never reaches the client.
- The task is the umbrella: it goes In Progress the moment the first part starts, and can only be submitted for review once every part is closed. From there it is the usual owner review, UAT and client approval — once, for the whole thing.
- People can join later, and a part nobody has worked on can be removed. Clients see the task, not how the team divided it.

**Streaks**
- A day is **kept** when someone submitted their timesheet for it and had nothing overdue on it. Days in a row make a streak, on the home page, per person and per team.
- A team keeps a day only when every one of its people kept it, so the team card names whoever still owes a timesheet.
- Today is never a verdict: it shows what is left to do — submit the day, clear what has slipped — and cannot break a run.
- **Milestones** turn a run into a perk, in **Settings → Streaks and perks**: a name, whether a person or a whole team keeps it, how many days, and what they get. The app counts days; the perks are yours.
- Only working days count, so a six-day week means Monday to Saturday and Sunday never breaks anything.

**Sending work back**
- A send-back needs a reason, and takes **screenshots** with it: paste, drop or pick them in the same dialog. Owner review, the review queue, the client portal and an owner recording the client's answer all carry them.
- Whoever picks the work up again sees those pictures beside the words — in the red "sent back" panel on the task and in its activity — so the deviation is shown, not described.

**Blocks: who works on what, when**
- The schedule is made of blocks — one sitting of one person's day. A task can have several: split across a day when work is interrupted, carried across days, and one per person when two people share it.
- A block may carry no task at all: standup, admin, an interview. Those can still name a project, so the hours land somewhere.
- Scheduling work for someone puts them on the task; moving a block to another row hands that sitting over; dragging it to the backlog takes it off and leaves the people in place.

**Team view** (`/team`)
- Everyone's day on a horizontal timeline: booked blocks, free slots, double-booking warnings and a "now" line. There is also a week view of hours booked against capacity.
- Logged time shows alongside task work, so a person's row is their whole day.
- Drag between people and times, or from the backlog of unassigned and unplaced work.

**Client portal**
- Clients log in to `/ob-projects`, see only their own projects' tasks, and approve work or request changes under **Approvals**.
- When a client answers by mail or on a call instead, the **project owner can record their decision** from the task panel — *Approve for the client* or *Client asked for changes*. The UAT entry is marked as decided on their behalf and the cycle log says who recorded it.
- Managers invite client contacts from **Clients → Client access**. A System Manager can create a set-password link when the site can't send email.

**Timesheets from My Day**
- The blocks on My Day *are* the hours: drag, resize and split them until the day reads true, then **Submit day** writes one ERPNext Timesheet for you, submitted, with a row per block.
- **Carried over** lists work started on an earlier day and not finished; one click puts it back on today.
- Scissors on a block split the sitting in two, for when something interrupted the work and it picked up again later.
- **Log time** records work that was never a task — standup, admin, an interview — as a block with no task, which goes in as a task-less row.
- Each row's activity type comes from the task's own override, else its task type's mapping, else the default (Settings → Timesheets), because ERPNext needs one on every line and the costing and billing rates hang off it.
- Hours on the same task add up across days through `Task.actual_time`: four hours today and two tomorrow read as six against the task's expected time.
- A submitted day is locked, in the app *and* in the API: its blocks can't be moved, resized, split or deleted, and nothing new can be added to it. Corrections are made in Desk. A row is marked *completed* only for a task this app has closed, since ERPNext closes every assignment on a task it completes.
- Installing switches on *Projects Settings → Ignore User/Employee Time Overlap*, because My Day allows overlapping blocks and the native check would otherwise reject the day.

**Money: cost, value and margin**
- **Cost per hour** comes from HR. A person's **Salary Structure Assignment** says what they are paid and from when, so their hourly cost is that pay divided by the working hours of the period it covers, times the overhead multiplier in Settings.
- **Value per hour** comes from the sale. A project is agreed as a price for a number of hours, so an hour of it is worth the one divided by the other. Fixed price is the default; time and materials is supported.
- **Both rates are frozen onto each timesheet row when a day is submitted**, so a raise or a re-negotiation never rewrites hours already booked. From there ERPNext's own costing, billing and project margin do the work.
- **What was sold** is recorded from the pipeline card: the agreed hours and the contract value, and a **Sales Order** raised against the project, so Accounts bill from the same document delivery is measured against.

**Reports** (System Managers only)
- **Delivery** — per project: tasks delivered, hours planned against hours logged and hours booked, the variance, what it was sold for, what it has cost, what it has earned and the margin, how long reviews and clients take to answer, and a read: *on pace*, *ahead*, *burning fast*, *over budget*, *nothing delivered yet*.
- **People** — per person over a period: capacity, hours logged, billable hours, hours booked but not yet submitted, utilisation, days worked against days submitted, their cost per hour and what their hours cost and were worth, tasks closed and tasks sent back.
- **Tasks** — the size a task was given against the hours it took, what it cost and its margin, how many sittings and over how many days, and what stands out: a long over-run, a suspiciously short one, rework, work untouched for a week, no size, overdue.
- Every report exports to CSV, and Tasks can be filtered to one flag or one project.

**Pinned views**
- Set the filters you keep coming back to, press **Pin this view**, and it lands in the sidebar — private to you, or shared with the team by a Projects Manager.
- A pin remembers the page, its filters, its grouping and which client it was showing. Changing a filter afterwards leaves the pin untouched.

**Also**
- Home, My Day (hour timeline), Review queue, Pipeline (drag projects between delivery stages) and Standup screens.
- Notifications through Frappe's Notification Log, limited to this app's work: review requests, send-backs, client decisions, closures, comments, clarifications, a morning digest, and Frappe's own alerts on Tasks and Projects. Desk notifications about anything else stay in Desk. They appear live in the app, and in the bell and by email per each person's notification settings.
- Search (Ctrl/Cmd+K) across tasks, projects and clients.
- Settings page: profile, notifications, task sizes, task types, modules, working hours, timesheet activities and the digest.
- Moves between apps both ways: the sidebar's app menu opens ERPNext or Desk, and Desk gets an **OB Projects** workspace with a shortcut back into the app.
- Dark mode and a mobile layout.

## Task statuses

Every task carries a **cycle status**. It is the one status the app shows, and only these moves are possible:

Client work:

```
Created → Assigned → In Progress → Submitted for Review → Owner Review
        → UAT Queued → Client Review → Client Approved → Closed
```

Internal work, and each part of a split task:

```
Created → Assigned → In Progress → Closed
```

| Status | What it means | Who moves it on |
|---|---|---|
| **Created** | Made, nobody on it yet | Anyone, by assigning it |
| **Assigned** | Someone has it, not started | The assignee (*Start work*) |
| **In Progress** | Being worked on | The assignee (*Submit for review*) |
| **Submitted for Review** | Waiting on the project owner | The owner |
| **Owner Review** | The owner is looking at it | The owner (*Approve* or *Send back*) |
| **Owner Rejected** | Sent back with a reason — returns to *In Progress* immediately | The assignee, by reworking it |
| **UAT Queued** | Approved, waiting for the client | The client |
| **Client Review** | The client is looking at it | The client (*Approve* or *Request changes*) |
| **Client Rejected** | Client asked for changes — returns to *In Progress* immediately | The assignee |
| **Client Approved** | Signed off | The owner (*Close task*) |
| **Closed** | Done. Assignments close with it | — |

Two moves happen without anyone pressing anything: *Submitted for Review → Owner Review* when the owner acts on it, and *UAT Queued → Client Review* when the client opens it. Both are written to the Task Cycle Log so the history still shows every hop.

Sending work back twice raises **Needs clarification** on the task, which anyone can also raise by hand.

**Parts** of a split task, and everything on an internal project, use the short flow above — *Start work*, then *Mark done*. They are never reviewed separately and never reach a client.

### Not statuses: the standup radar's reasons

The Standup screen tags each task with why it is on your radar. These are not statuses:

| Tag | Means |
|---|---|
| Sent back | Bounced from review — rework first |
| Needs clarification | Flagged, or sent back twice |
| Overdue | Its **due date** has passed |
| Slipped | Worked on an earlier day, with nothing booked since |
| Waiting | Sitting with the reviewer or the client |
| Today | On today's plan |

## Settings

**Settings → You**

| Section | What it does |
|---|---|
| Profile | Your name and photo, and dark mode |
| Notifications | Whether this app notifies you at all, and whether its updates also reach you by email |

**Settings → Workspace** (Projects Managers and System Managers only)

| Section | What it does |
|---|---|
| Teams | Who works together. Work carries a team, and people can be in several. |
| Streaks and perks | What a run of kept days earns: a name, whether a person or the whole team keeps it, how many days in a row, and the perk. |
| Task sizes | The size list (XS 15 min … XL 4 hours). A size sets the task's expected time and the length a dragged block books. Renaming carries the tasks with it; a size in use can't be deleted. |
| Task types | The kinds of work you do. These are ERPNext Task Types, so Desk and reports share the list. |
| Modules | The parts of a client's system you deliver (Accounts, Sales, Inventory …), used for filtering, grouping and the Modules screen. |
| Working hours | The working day, each person's daily capacity, **how many days a week you work** (six for Monday–Saturday) and the **overhead multiplier** used to turn a salary into an hourly cost. Also the morning digest switch. |
| Timesheets | The service item hours are sold as, the default activity type, a Task Type → Activity Type mapping (ERPNext needs an activity on every timesheet row, and rates hang off it), and whether submitting work for review creates a review task for the project owner, and how long a review is expected to take. |

## Roadmap

Done and in use:

- Boards, the task panel, checklists, comments and files
- The delivery lifecycle end to end, including client sign-off
- Team timeline, My Day, blocks, splitting a task per person
- Timesheets submitted from My Day, with activities and billable flags
- Modules, pinned views, notifications scoped to this app, Desk and app switching
- Project effort estimates and the pipeline's run rate
- Reports for System Managers: delivery, people and tasks, with CSV export
- Cost from HR salaries, value from the agreed price, and margin per project, person and task

Next, roughly in order:

- **Reporting, deeper:** hours by module and by client across projects, and a period-on-period trend rather than a snapshot
- **Capacity planning:** a week view that answers "can we take this on?" before work is promised
- **Client portal depth:** attachments on client comments, and a digest of what is waiting for them
- **Recurring work:** templates for the repeatable parts of an implementation
- **Desk search from the app:** an optional toggle so the command palette can reach Desk documents (designed, not built)
- **Mobile:** the day and the task panel are usable on a phone; the boards are not yet

## Who can do what

| Person | How the app recognises them | Can |
|---|---|---|
| Team member | Has an **Employee** record, or is a System Manager | Use the full app: create, edit, assign, move tasks |
| Project owner | `Project Owner` on the project | Approve, send back and close that project's tasks |
| Manager | **Projects Manager** or **System Manager** role | Change workspace settings (sizes, types, modules, working hours), share pinned views |
| Client | Website user whose **Contact** is linked to the **Customer** | See their tasks, comment, approve or request changes |

Tasks can be deleted by the project owner, a System Manager, or the person who created the task. The task's review history, UAT entries, assignments, comments and notifications are removed with it.

## Requirements

- Frappe Framework v16, ERPNext, and Frappe HR (HRMS) for salary-based costing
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
- this app's doctypes: blocks (OB Time Entry), task sizes, modules, saved views, the cycle log, the UAT queue and the settings single
- default task types, sizes, modules and the activity mapping
- the "Task Update" notification type, and a Desk workspace linking back into the app
- *Projects Settings → Ignore User/Employee Time Overlap*, because My Day allows overlapping blocks (a site-wide ERPNext setting)

The build writes the bundle to `ob_projects/public/frontend` and the page to `ob_projects/www/ob-projects.html`. Both are git-ignored, so run `yarn build` on every deploy.

## Development

```bash
cd apps/ob_projects/frontend
yarn dev        # Vite dev server; API calls are proxied to your bench
```

| Path | What lives there |
|---|---|
| `ob_projects/api/` | Whitelisted APIs: `tasks`, `teams`, `parts`, `blocks`, `boards`, `lifecycle`, `team`, `modules`, `views`, `timesheets`, `uat`, `projects`, `client_access`, `notifications`, `settings`, `meta`, `session` |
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
- **User Permissions on the User doctype.** Frappe filters a list by every Link field whose target has a User Permission for that person, so a permission like "this user may only see their own User record" hides tasks owned by anyone else. The app's Link-to-User fields (project owner, who sent it back, who asked for clarification) set `ignore_user_permissions`, which is what keeps tasks visible to the person who created them.
- **frappe-ui 0.1.278:**
  - `toast` is an object (`toast.create`), not a function. Use `showToast` from `src/utils/toast.js`.
  - `Button` and `Dropdown` string icons come from Feather unless prefixed `lucide-` (e.g. `lucide-ellipsis`).
  - Picker and menu popups render at body level with no z-index. `src/index.css` lifts them above the side panels.
  - Picker and editor-toolbar buttons have no `type`. Inside a `<form>` with a submit handler they submit it, so dialogs only save from their own buttons.
  - `Autocomplete` with `multiple` needs option objects as its value.

## For agents and contributors

`CLAUDE.md` in this folder is the working guide: the shape of the code, the
handful of Frappe and ERPNext behaviours this app is built around, the frappe-ui
quirks that have caused real bugs, and how to run the tests and the site.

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
