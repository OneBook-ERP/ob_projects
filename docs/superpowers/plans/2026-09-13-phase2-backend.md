# OB Projects — Phase 2 Backend: Lifecycle Engine + Remaining Read/Write APIs Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the `transition_task` lifecycle engine and the remaining 6 backend functions Phase 2's frontend wiring needs — `get_home_summary`, `get_my_day`, `schedule_task`/`reschedule_task`, `get_delivery_pipeline`, `get_standup_radar`, `respond_to_uat`.

**Architecture:** Four new small modules under `ob_projects/api/`, split by concern: `lifecycle.py` (the state-machine engine — write, and the riskiest logic in this plan), `scheduling.py` (My Day actions — write), `uat.py` (client decision — write), plus 4 new functions appended to the existing `boards.py` (reads, same file Phase 1 built). This keeps `boards.py` pure-read as it was in Phase 1, and gives the one genuinely complex piece (the engine) its own focused file.

**Tech Stack:** Frappe Framework v16, Python, MariaDB. No frontend work in this plan (see the sibling Phase 2 Frontend plan).

**Spec:** `docs/superpowers/specs/2026-09-13-phase2-data-wiring-design.md` sections 2 and 3.

## Global Constraints

- Bench: `project-bench`. Dev site: `project.localhost`. Test site: `project-test.localhost` — never run tests against the dev site.
- Testing convention: `frappe.tests.IntegrationTestCase`, `IGNORE_TEST_RECORD_DEPENDENCIES` where a linked doctype's fixture chain is a problem (established pattern from Phase 1 — see `ob_projects/tests/test_api_boards.py` for the reference shape).
- Every write endpoint in this plan checks permission before mutating: `transition_task`/`schedule_task`/`reschedule_task` check write permission on the Task being changed; `respond_to_uat` checks read permission on the underlying Customer (same pattern Phase 1's `get_uat_queue` uses).
- `transition_task`'s adjacency map (the only legal transitions this plan's engine drives) is exactly: `Created→Assigned`, `Assigned→In Progress`, `In Progress→Submitted for Review`, `Submitted for Review→Owner Review`, `Owner Review→UAT Queued`, `Owner Review→Owner Rejected` (which auto-resolves to `In Progress` in the same call). No other transitions are implemented — `Client Review`/`Client Rejected`/`Client Approved`/`Closed` are out of scope for this plan (PRD Phase 3).
- Rejection reason is mandatory at the API layer (`frappe.throw` if missing), not just enforced in a UI.
- Never `git commit --amend`, `git reset`, `git rebase`, or `git checkout` — new commits only, same as every prior plan on this branch. This branch is shared with the sibling Phase 2 Frontend plan running concurrently — expect unrelated `frontend/` changes in the working tree; leave them alone.

---

### Task 1: `transition_task` lifecycle engine

**Files:**
- Create: `ob_projects/api/lifecycle.py`
- Test: `ob_projects/tests/test_lifecycle.py`

**Interfaces:**
- Produces: `ob_projects.api.lifecycle.transition_task(task_name: str, to_status: str, reason: str | None = None) -> str` (returns the task's resulting `cycle_status`), whitelisted (POST). This is the only function later tasks in the sibling frontend plan call for Owner Queue approve/reject actions.
- Consumes: `Task.cycle_status`, `Task.project_owner`, `Task.bounce_count`, `Task.last_rejection_reason`, `Task.last_rejection_by`, `Task.needs_clarification` (all Phase 1 custom fields), and the `Task Cycle Log` doctype (Phase 1).

- [ ] **Step 1: Write the failing tests**

```python
import frappe
from frappe.tests import IntegrationTestCase

from ob_projects.api.lifecycle import transition_task


class TestTransitionTask(IntegrationTestCase):
	def _make_task(self, **kwargs):
		project = frappe.get_doc(doctype="Project", project_name="Lifecycle Test Project").insert()
		defaults = dict(doctype="Task", subject="Lifecycle Test Task", project=project.name)
		defaults.update(kwargs)
		return frappe.get_doc(defaults).insert()

	def test_advances_to_legal_next_status(self):
		task = self._make_task()
		self.assertEqual(task.cycle_status, "Created")

		result = transition_task(task.name, "Assigned")

		self.assertEqual(result, "Assigned")
		task.reload()
		self.assertEqual(task.cycle_status, "Assigned")

	def test_illegal_transition_raises(self):
		task = self._make_task()
		self.assertRaises(frappe.ValidationError, transition_task, task.name, "Owner Review")

	def test_reject_without_reason_raises(self):
		task = self._make_task(cycle_status="Owner Review")
		self.assertRaises(frappe.ValidationError, transition_task, task.name, "Owner Rejected")

	def test_reject_increments_bounce_and_resolves_to_in_progress(self):
		task = self._make_task(cycle_status="Owner Review")

		result = transition_task(task.name, "Owner Rejected", reason="Needs more detail")

		self.assertEqual(result, "In Progress")
		task.reload()
		self.assertEqual(task.cycle_status, "In Progress")
		self.assertEqual(task.bounce_count, 1)
		self.assertEqual(task.last_rejection_reason, "Needs more detail")
		self.assertEqual(task.last_rejection_by, frappe.session.user)
		self.assertEqual(task.needs_clarification, 0)

		logs = frappe.get_all(
			"Task Cycle Log",
			filters={"task": task.name},
			fields=["from_status", "to_status"],
			order_by="timestamp asc",
		)
		self.assertEqual(len(logs), 2)
		self.assertEqual((logs[0]["from_status"], logs[0]["to_status"]), ("Owner Review", "Owner Rejected"))
		self.assertEqual((logs[1]["from_status"], logs[1]["to_status"]), ("Owner Rejected", "In Progress"))

	def test_needs_clarification_set_at_second_bounce(self):
		task = self._make_task(cycle_status="Owner Review", bounce_count=1)

		transition_task(task.name, "Owner Rejected", reason="Still not right")

		task.reload()
		self.assertEqual(task.bounce_count, 2)
		self.assertEqual(task.needs_clarification, 1)

	def test_raises_permission_error_without_task_write_permission(self):
		test_user = frappe.get_doc(
			doctype="User",
			email="lifecycle-noperm@example.com",
			first_name="No Perm",
			send_welcome_email=0,
		).insert(ignore_permissions=True)

		task = self._make_task()
		original_user = frappe.session.user
		try:
			frappe.set_user(test_user.email)
			self.assertRaises(frappe.PermissionError, transition_task, task.name, "Assigned")
		finally:
			frappe.set_user(original_user)
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
bench --site project-test.localhost run-tests --module ob_projects.tests.test_lifecycle
```

Expected: FAIL — `ModuleNotFoundError: No module named 'ob_projects.api.lifecycle'`.

- [ ] **Step 3: Write the implementation**

```python
import frappe
from frappe.utils import now_datetime

ADJACENCY = {
	"Created": ["Assigned"],
	"Assigned": ["In Progress"],
	"In Progress": ["Submitted for Review"],
	"Submitted for Review": ["Owner Review"],
	"Owner Review": ["UAT Queued", "Owner Rejected"],
}


@frappe.whitelist()
def transition_task(task_name, to_status, reason=None):
	if not frappe.has_permission("Task", "write", task_name):
		frappe.throw("Not permitted", frappe.PermissionError)

	task = frappe.get_doc("Task", task_name)
	current_status = task.cycle_status
	legal_next = ADJACENCY.get(current_status, [])
	if to_status not in legal_next:
		frappe.throw(f"Cannot transition from {current_status} to {to_status}")

	actor_role = "Project Owner" if frappe.session.user == task.project_owner else "Team Member"

	if to_status == "Owner Rejected":
		if not reason:
			frappe.throw("A reason is required to reject a task")

		_log_transition(task_name, current_status, "Owner Rejected", actor_role, reason)

		task.bounce_count = (task.bounce_count or 0) + 1
		task.last_rejection_reason = reason
		task.last_rejection_by = frappe.session.user
		task.needs_clarification = 1 if task.bounce_count >= 2 else 0
		task.cycle_status = "In Progress"
		task.save(ignore_permissions=True)

		_log_transition(task_name, "Owner Rejected", "In Progress", actor_role, None)
		return task.cycle_status

	task.cycle_status = to_status
	task.save(ignore_permissions=True)
	_log_transition(task_name, current_status, to_status, actor_role, reason)
	return task.cycle_status


def _log_transition(task_name, from_status, to_status, actor_role, reason):
	frappe.get_doc(
		doctype="Task Cycle Log",
		task=task_name,
		from_status=from_status,
		to_status=to_status,
		actor=frappe.session.user,
		actor_role=actor_role,
		reason=reason,
		timestamp=now_datetime(),
	).insert(ignore_permissions=True)
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
bench --site project-test.localhost run-tests --module ob_projects.tests.test_lifecycle -v
```

Expected: PASS (6 tests).

- [ ] **Step 5: Commit**

```bash
cd /workspace/development/project-bench/apps/ob_projects
git add ob_projects/api/lifecycle.py ob_projects/tests/test_lifecycle.py
git commit -m "feat: add transition_task lifecycle engine"
```

---

### Task 2: `get_home_summary`

**Files:**
- Modify: `ob_projects/api/boards.py`
- Modify: `ob_projects/tests/test_api_boards.py`

**Interfaces:**
- Produces: `ob_projects.api.boards.get_home_summary(user: str | None = None) -> dict` with keys `due_today`, `overdue`, `completed_today`, `completion_pct`. Whitelisted.
- Independent of Task 1 — no shared code, can be built in parallel.

- [ ] **Step 1: Write the failing test (append to `test_api_boards.py`, add `get_home_summary` to the import line)**

```python
	def test_home_summary_counts_and_completion_pct(self):
		project = frappe.get_doc(doctype="Project", project_name="Home Summary Test Project").insert()
		today = frappe.utils.today()
		yesterday = frappe.utils.add_days(today, -1)

		from frappe.desk.form.assign_to import add as assign_to

		due_task = frappe.get_doc(
			doctype="Task", subject="Due Today", project=project.name, planned_date=today
		).insert()
		assign_to({"doctype": "Task", "name": due_task.name, "assign_to": [frappe.session.user]})

		done_task = frappe.get_doc(
			doctype="Task",
			subject="Done Today",
			project=project.name,
			planned_date=today,
			cycle_status="Closed",
		).insert()
		assign_to({"doctype": "Task", "name": done_task.name, "assign_to": [frappe.session.user]})

		overdue_task = frappe.get_doc(
			doctype="Task", subject="Overdue", project=project.name, planned_date=yesterday
		).insert()
		assign_to({"doctype": "Task", "name": overdue_task.name, "assign_to": [frappe.session.user]})

		result = get_home_summary(user=frappe.session.user)

		self.assertEqual(result["due_today"], 1)
		self.assertEqual(result["completed_today"], 1)
		self.assertEqual(result["overdue"], 1)
		self.assertEqual(result["completion_pct"], 50.0)
```

- [ ] **Step 2: Run test to verify it fails**

```bash
bench --site project-test.localhost run-tests --module ob_projects.tests.test_api_boards --test test_home_summary_counts_and_completion_pct
```

Expected: FAIL — `ImportError: cannot import name 'get_home_summary'`.

- [ ] **Step 3: Write the implementation (append to `ob_projects/api/boards.py`)**

```python
@frappe.whitelist()
def get_home_summary(user=None):
	user = user or frappe.session.user
	if user != frappe.session.user and "System Manager" not in frappe.get_roles():
		frappe.throw("Not permitted", frappe.PermissionError)

	today = frappe.utils.today()
	task_names = frappe.get_all(
		"ToDo",
		filters={"reference_type": "Task", "allocated_to": user, "status": "Open"},
		pluck="reference_name",
	)
	if not task_names:
		return {"due_today": 0, "overdue": 0, "completed_today": 0, "completion_pct": 0}

	due_today = frappe.db.count(
		"Task",
		filters={"name": ["in", task_names], "planned_date": today, "cycle_status": ["!=", "Closed"]},
	)
	overdue = frappe.db.count(
		"Task",
		filters={"name": ["in", task_names], "planned_date": ["<", today], "cycle_status": ["!=", "Closed"]},
	)
	completed_today = frappe.db.count(
		"Task",
		filters={"name": ["in", task_names], "planned_date": today, "cycle_status": "Closed"},
	)
	total_today = due_today + completed_today
	completion_pct = round((completed_today / total_today) * 100, 1) if total_today else 0

	return {
		"due_today": due_today,
		"overdue": overdue,
		"completed_today": completed_today,
		"completion_pct": completion_pct,
	}
```

- [ ] **Step 4: Run test to verify it passes**

```bash
bench --site project-test.localhost run-tests --module ob_projects.tests.test_api_boards -v
```

Expected: PASS (all tests in the file, including the new one).

- [ ] **Step 5: Commit**

```bash
cd /workspace/development/project-bench/apps/ob_projects
git add ob_projects/api/boards.py ob_projects/tests/test_api_boards.py
git commit -m "feat: add get_home_summary API"
```

---

### Task 3: `get_my_day`

**Files:**
- Modify: `ob_projects/api/boards.py`
- Modify: `ob_projects/tests/test_api_boards.py`

**Interfaces:**
- Produces: `ob_projects.api.boards.get_my_day(date: str) -> list[dict]`, whitelisted. Fields returned: `name, subject, project, cycle_status, planned_start, planned_end`, ordered `planned_start asc`.
- Independent of Tasks 1-2 — parallelizable.

- [ ] **Step 1: Write the failing test (append, update import line)**

```python
	def test_my_day_returns_only_todays_assigned_tasks(self):
		project = frappe.get_doc(doctype="Project", project_name="My Day Test Project").insert()
		today = frappe.utils.today()
		tomorrow = frappe.utils.add_days(today, 1)

		from frappe.desk.form.assign_to import add as assign_to

		today_task = frappe.get_doc(
			doctype="Task",
			subject="Today Task",
			project=project.name,
			planned_date=today,
			planned_start=f"{today} 09:00:00",
			planned_end=f"{today} 10:00:00",
		).insert()
		assign_to({"doctype": "Task", "name": today_task.name, "assign_to": [frappe.session.user]})

		tomorrow_task = frappe.get_doc(
			doctype="Task", subject="Tomorrow Task", project=project.name, planned_date=tomorrow
		).insert()
		assign_to({"doctype": "Task", "name": tomorrow_task.name, "assign_to": [frappe.session.user]})

		result = get_my_day(date=today)
		names = [row["name"] for row in result]

		self.assertIn(today_task.name, names)
		self.assertNotIn(tomorrow_task.name, names)
```

- [ ] **Step 2: Run test to verify it fails**

```bash
bench --site project-test.localhost run-tests --module ob_projects.tests.test_api_boards --test test_my_day_returns_only_todays_assigned_tasks
```

Expected: FAIL — `ImportError: cannot import name 'get_my_day'`.

- [ ] **Step 3: Write the implementation (append)**

```python
@frappe.whitelist()
def get_my_day(date):
	task_names = frappe.get_all(
		"ToDo",
		filters={"reference_type": "Task", "allocated_to": frappe.session.user, "status": "Open"},
		pluck="reference_name",
	)
	if not task_names:
		return []

	return frappe.get_all(
		"Task",
		filters={"name": ["in", task_names], "planned_date": date},
		fields=["name", "subject", "project", "cycle_status", "planned_start", "planned_end"],
		order_by="planned_start asc",
	)
```

- [ ] **Step 4: Run test to verify it passes**

```bash
bench --site project-test.localhost run-tests --module ob_projects.tests.test_api_boards -v
```

Expected: PASS (all tests).

- [ ] **Step 5: Commit**

```bash
cd /workspace/development/project-bench/apps/ob_projects
git add ob_projects/api/boards.py ob_projects/tests/test_api_boards.py
git commit -m "feat: add get_my_day API"
```

---

### Task 4: `schedule_task` / `reschedule_task`

**Files:**
- Create: `ob_projects/api/scheduling.py`
- Test: `ob_projects/tests/test_scheduling.py`

**Interfaces:**
- Produces: `ob_projects.api.scheduling.schedule_task(task_name, planned_start, planned_end) -> dict` and `.reschedule_task(...)` (identical body, two whitelisted names per the PRD's API table). Both return `{"planned_start", "planned_end", "planned_date"}`.
- Independent of Tasks 1-3 — parallelizable.

- [ ] **Step 1: Write the failing tests**

```python
import frappe
from frappe.tests import IntegrationTestCase

from ob_projects.api.scheduling import schedule_task, reschedule_task


class TestScheduling(IntegrationTestCase):
	def _make_task(self):
		project = frappe.get_doc(doctype="Project", project_name="Scheduling Test Project").insert()
		return frappe.get_doc(doctype="Task", subject="Scheduling Test Task", project=project.name).insert()

	def test_schedule_task_sets_planned_fields(self):
		task = self._make_task()

		result = schedule_task(task.name, "2026-02-01 09:00:00", "2026-02-01 10:00:00")

		self.assertEqual(str(result["planned_date"]), "2026-02-01")
		task.reload()
		self.assertEqual(str(task.planned_date), "2026-02-01")

	def test_reschedule_task_updates_existing_schedule(self):
		task = self._make_task()
		schedule_task(task.name, "2026-02-01 09:00:00", "2026-02-01 10:00:00")

		reschedule_task(task.name, "2026-02-02 11:00:00", "2026-02-02 12:00:00")

		task.reload()
		self.assertEqual(str(task.planned_date), "2026-02-02")

	def test_raises_permission_error_without_task_write_permission(self):
		test_user = frappe.get_doc(
			doctype="User",
			email="scheduling-noperm@example.com",
			first_name="No Perm",
			send_welcome_email=0,
		).insert(ignore_permissions=True)

		task = self._make_task()
		original_user = frappe.session.user
		try:
			frappe.set_user(test_user.email)
			self.assertRaises(
				frappe.PermissionError, schedule_task, task.name, "2026-02-01 09:00:00", "2026-02-01 10:00:00"
			)
		finally:
			frappe.set_user(original_user)
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
bench --site project-test.localhost run-tests --module ob_projects.tests.test_scheduling
```

Expected: FAIL — `ModuleNotFoundError: No module named 'ob_projects.api.scheduling'`.

- [ ] **Step 3: Write the implementation**

```python
import frappe
from frappe.utils import get_datetime


def _set_schedule(task_name, planned_start, planned_end):
	if not frappe.has_permission("Task", "write", task_name):
		frappe.throw("Not permitted", frappe.PermissionError)

	task = frappe.get_doc("Task", task_name)
	task.planned_start = planned_start
	task.planned_end = planned_end
	task.planned_date = get_datetime(planned_start).date()
	task.save(ignore_permissions=True)
	return {
		"planned_start": task.planned_start,
		"planned_end": task.planned_end,
		"planned_date": task.planned_date,
	}


@frappe.whitelist()
def schedule_task(task_name, planned_start, planned_end):
	return _set_schedule(task_name, planned_start, planned_end)


@frappe.whitelist()
def reschedule_task(task_name, planned_start, planned_end):
	return _set_schedule(task_name, planned_start, planned_end)
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
bench --site project-test.localhost run-tests --module ob_projects.tests.test_scheduling -v
```

Expected: PASS (3 tests).

- [ ] **Step 5: Commit**

```bash
cd /workspace/development/project-bench/apps/ob_projects
git add ob_projects/api/scheduling.py ob_projects/tests/test_scheduling.py
git commit -m "feat: add schedule_task and reschedule_task APIs"
```

---

### Task 5: `get_delivery_pipeline`

**Files:**
- Modify: `ob_projects/api/boards.py`
- Modify: `ob_projects/tests/test_api_boards.py`

**Interfaces:**
- Produces: `ob_projects.api.boards.get_delivery_pipeline() -> dict[str, list[dict]]`, whitelisted. Keys are the 6 `delivery_stage` values (always all 6 present, even if empty), values are lists of `{name, project_name, customer, delivery_stage}`.
- Independent of Tasks 1-4 — parallelizable.

- [ ] **Step 1: Write the failing test (append, update import line)**

```python
	def test_delivery_pipeline_groups_projects_by_stage(self):
		onboarding_project = frappe.get_doc(
			doctype="Project", project_name="Pipeline Onboarding Project", delivery_stage="Onboarding"
		).insert()
		delivery_project = frappe.get_doc(
			doctype="Project", project_name="Pipeline Delivery Project", delivery_stage="In Delivery"
		).insert()

		result = get_delivery_pipeline()

		self.assertIn("Onboarding", result)
		self.assertIn("In Delivery", result)
		onboarding_names = [p["name"] for p in result["Onboarding"]]
		delivery_names = [p["name"] for p in result["In Delivery"]]
		self.assertIn(onboarding_project.name, onboarding_names)
		self.assertIn(delivery_project.name, delivery_names)
		self.assertNotIn(delivery_project.name, onboarding_names)
```

- [ ] **Step 2: Run test to verify it fails**

```bash
bench --site project-test.localhost run-tests --module ob_projects.tests.test_api_boards --test test_delivery_pipeline_groups_projects_by_stage
```

Expected: FAIL — `ImportError: cannot import name 'get_delivery_pipeline'`.

- [ ] **Step 3: Write the implementation (append)**

```python
@frappe.whitelist()
def get_delivery_pipeline():
	if not frappe.has_permission("Project", "read"):
		frappe.throw("Not permitted", frappe.PermissionError)

	projects = frappe.get_all(
		"Project",
		fields=["name", "project_name", "customer", "delivery_stage"],
		order_by="modified desc",
	)

	pipeline = {stage: [] for stage in ["Onboarding", "Kickoff", "In Delivery", "UAT", "Go-Live", "Closed"]}
	for project in projects:
		pipeline.setdefault(project["delivery_stage"], []).append(project)
	return pipeline
```

- [ ] **Step 4: Run test to verify it passes**

```bash
bench --site project-test.localhost run-tests --module ob_projects.tests.test_api_boards -v
```

Expected: PASS (all tests).

- [ ] **Step 5: Commit**

```bash
cd /workspace/development/project-bench/apps/ob_projects
git add ob_projects/api/boards.py ob_projects/tests/test_api_boards.py
git commit -m "feat: add get_delivery_pipeline API"
```

---

### Task 6: `get_standup_radar`

**Files:**
- Modify: `ob_projects/api/boards.py`
- Modify: `ob_projects/tests/test_api_boards.py`

**Interfaces:**
- Produces: `ob_projects.api.boards.get_standup_radar(user: str | None = None, date: str | None = None) -> list[dict]`, whitelisted. Fields: `name, subject, project, cycle_status, bounce_count, planned_date`, ordered `bounce_count desc, planned_date asc`.
- Independent of Tasks 1-5 — parallelizable.

- [ ] **Step 1: Write the failing test (append, update import line)**

```python
	def test_standup_radar_sorts_bounced_tasks_first(self):
		project = frappe.get_doc(doctype="Project", project_name="Standup Test Project").insert()
		today = frappe.utils.today()

		from frappe.desk.form.assign_to import add as assign_to

		low_bounce_task = frappe.get_doc(
			doctype="Task",
			subject="Low Bounce",
			project=project.name,
			planned_date=today,
			bounce_count=0,
		).insert()
		assign_to({"doctype": "Task", "name": low_bounce_task.name, "assign_to": [frappe.session.user]})

		high_bounce_task = frappe.get_doc(
			doctype="Task",
			subject="High Bounce",
			project=project.name,
			planned_date=today,
			bounce_count=3,
		).insert()
		assign_to({"doctype": "Task", "name": high_bounce_task.name, "assign_to": [frappe.session.user]})

		closed_task = frappe.get_doc(
			doctype="Task",
			subject="Closed",
			project=project.name,
			planned_date=today,
			cycle_status="Closed",
		).insert()
		assign_to({"doctype": "Task", "name": closed_task.name, "assign_to": [frappe.session.user]})

		result = get_standup_radar(user=frappe.session.user, date=today)
		names = [row["name"] for row in result]

		self.assertEqual(names[0], high_bounce_task.name)
		self.assertIn(low_bounce_task.name, names)
		self.assertNotIn(closed_task.name, names)
```

- [ ] **Step 2: Run test to verify it fails**

```bash
bench --site project-test.localhost run-tests --module ob_projects.tests.test_api_boards --test test_standup_radar_sorts_bounced_tasks_first
```

Expected: FAIL — `ImportError: cannot import name 'get_standup_radar'`.

- [ ] **Step 3: Write the implementation (append)**

```python
@frappe.whitelist()
def get_standup_radar(user=None, date=None):
	user = user or frappe.session.user
	if user != frappe.session.user and "System Manager" not in frappe.get_roles():
		frappe.throw("Not permitted", frappe.PermissionError)

	date = date or frappe.utils.today()
	task_names = frappe.get_all(
		"ToDo",
		filters={"reference_type": "Task", "allocated_to": user, "status": "Open"},
		pluck="reference_name",
	)
	if not task_names:
		return []

	return frappe.get_all(
		"Task",
		filters={
			"name": ["in", task_names],
			"planned_date": ["<=", date],
			"cycle_status": ["not in", ["Closed", "Client Approved"]],
		},
		fields=["name", "subject", "project", "cycle_status", "bounce_count", "planned_date"],
		order_by="bounce_count desc, planned_date asc",
	)
```

- [ ] **Step 4: Run test to verify it passes**

```bash
bench --site project-test.localhost run-tests --module ob_projects.tests.test_api_boards -v
```

Expected: PASS (all tests).

- [ ] **Step 5: Commit**

```bash
cd /workspace/development/project-bench/apps/ob_projects
git add ob_projects/api/boards.py ob_projects/tests/test_api_boards.py
git commit -m "feat: add get_standup_radar API"
```

---

### Task 7: `respond_to_uat`

**Files:**
- Create: `ob_projects/api/uat.py`
- Test: `ob_projects/tests/test_uat.py`

**Interfaces:**
- Produces: `ob_projects.api.uat.respond_to_uat(name: str, client_decision: str, client_comment: str | None = None) -> str` (returns the resulting `client_decision`), whitelisted (POST).
- Independent of Tasks 1-6 — parallelizable.

- [ ] **Step 1: Write the failing tests**

```python
import frappe
from frappe.tests import IntegrationTestCase

from ob_projects.api.uat import respond_to_uat


class TestRespondToUat(IntegrationTestCase):
	def _make_uat_entry(self):
		customer = frappe.get_doc(
			doctype="Customer", customer_name="UAT Response Test Customer", customer_type="Company"
		).insert()
		project = frappe.get_doc(
			doctype="Project", project_name="UAT Response Test Project", customer=customer.name
		).insert()
		task = frappe.get_doc(
			doctype="Task", subject="UAT Response Test Task", project=project.name
		).insert()
		entry = frappe.get_doc(
			doctype="Client UAT Queue", project=project.name, customer=customer.name, task=task.name
		).insert()
		return entry

	def test_approve_sets_decision_and_metadata(self):
		entry = self._make_uat_entry()

		result = respond_to_uat(entry.name, "Approved", client_comment="Looks good")

		self.assertEqual(result, "Approved")
		entry.reload()
		self.assertEqual(entry.client_decision, "Approved")
		self.assertEqual(entry.client_comment, "Looks good")
		self.assertEqual(entry.approved_by, frappe.session.user)
		self.assertIsNotNone(entry.approved_on)

	def test_invalid_decision_raises(self):
		entry = self._make_uat_entry()
		self.assertRaises(frappe.ValidationError, respond_to_uat, entry.name, "Maybe")

	def test_raises_permission_error_when_user_lacks_read_permission(self):
		entry = self._make_uat_entry()
		test_user = frappe.get_doc(
			doctype="User",
			email="uat-response-noperm@example.com",
			first_name="No Perm",
			send_welcome_email=0,
		).insert(ignore_permissions=True)

		original_user = frappe.session.user
		try:
			frappe.set_user(test_user.email)
			self.assertRaises(frappe.PermissionError, respond_to_uat, entry.name, "Approved")
		finally:
			frappe.set_user(original_user)
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
bench --site project-test.localhost run-tests --module ob_projects.tests.test_uat
```

Expected: FAIL — `ModuleNotFoundError: No module named 'ob_projects.api.uat'`.

- [ ] **Step 3: Write the implementation**

```python
import frappe
from frappe.utils import now_datetime


@frappe.whitelist()
def respond_to_uat(name, client_decision, client_comment=None):
	if client_decision not in ("Approved", "Rejected"):
		frappe.throw("client_decision must be 'Approved' or 'Rejected'")

	entry = frappe.get_doc("Client UAT Queue", name)
	if not frappe.has_permission("Customer", "read", entry.customer):
		frappe.throw("Not permitted", frappe.PermissionError)

	entry.client_decision = client_decision
	entry.client_comment = client_comment
	entry.approved_by = frappe.session.user
	entry.approved_on = now_datetime()
	entry.save(ignore_permissions=True)
	return entry.client_decision
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
bench --site project-test.localhost run-tests --module ob_projects.tests.test_uat -v
```

Expected: PASS (3 tests).

- [ ] **Step 5: Commit**

```bash
cd /workspace/development/project-bench/apps/ob_projects
git add ob_projects/api/uat.py ob_projects/tests/test_uat.py
git commit -m "feat: add respond_to_uat API"
```

---

## Plan self-review notes

- **Spec coverage:** all 6 backend functions from the Phase 2 design spec (section 2 and 3) have a task: `transition_task`, `get_home_summary`, `get_my_day`, `schedule_task`/`reschedule_task`, `get_delivery_pipeline`, `get_standup_radar`, `respond_to_uat` — that's 7 tasks covering 8 function names (schedule/reschedule share one task, per the spec's explicit note that they're intentionally-duplicate names, not accidentally-duplicated logic).
- **Explicitly out of scope:** the Client Review portion of the lifecycle engine, `User Streak`/gamification, `quick_add_task`, `Task Detail Drawer` backing (checklist/attachments/comments beyond what already exists) — all deferred per the design spec.
- **Parallelization:** Task 1 (the engine) is standalone. Tasks 2, 3, 5, 6 all modify `boards.py`/`test_api_boards.py` sequentially (same file-sharing constraint established in Phase 1 — dispatch in listed order, not concurrently). Tasks 4 and 7 are each their own new files, fully independent of everything else and of each other — can run in parallel with Task 1 or with each other, but not concurrently with whichever of Tasks 2/3/5/6 is currently active, per the same one-implementer-at-a-time rule Phase 1 used.
- **Cross-plan file overlap:** none expected — this plan touches only `ob_projects/api/` and `ob_projects/tests/`; the sibling Phase 2 Frontend plan touches only `frontend/`. If both plans need to know about each other's whitelisted method names (frontend calling these APIs by name), that's a read-only dependency, not a file conflict.
