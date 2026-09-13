# OB Projects — Phase 1: Data Model & Read APIs Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Stand up the Phase 1 slice of the OneBook Task & Timesheet App PRD — the new doctypes, custom fields, and read-only aggregation APIs that every later phase (lifecycle engine, client portal, My Day, gamification) builds on.

**Architecture:** Pure backend slice inside the existing `ob_projects` Frappe app. New child/log/queue doctypes are added under the `OB Projects` module; custom fields are bolted onto the core `Task`, `Project`, and `Customer` doctypes programmatically (via `create_custom_fields`, run both as an `after_install` hook and as a migration patch, since the app is already installed on `project.localhost`); five whitelisted read-only functions expose board/queue data to the (not-yet-built) Vue frontend.

**Tech Stack:** Frappe Framework v16 (`version-16` branch), Python, MariaDB. No frontend work in this plan.

**Spec:** `docs/superpowers/specs/2026-09-13-ob-projects-ui-design.md` (UI/nav spec — this plan supplies the backend data those screens will read) and PRD section 2 (Data Model), section 8 (API Endpoints), section 11 Phase 1.

## Global Constraints

- Bench: `project-bench` at `/workspace/development/project-bench`. Always run bare `bench`, always pass `--site` explicitly.
- Dev site: `project.localhost` (has `frappe`, `erpnext`, `ob_projects` already installed).
- Test site: `project-test.localhost` — created in Task 1, used for every `run-tests` command in this plan. Never run tests against `project.localhost`.
- Module for all new doctypes/fields: `OB Projects` (folder `ob_projects/ob_projects/ob_projects/`).
- Never `mkdir` a doctype folder — write the JSON + `__init__.py`, `bench migrate` creates the rest.
- `cycle_status` options (exact, PRD section 2), used verbatim in every task below:
  `Created\nAssigned\nIn Progress\nSubmitted for Review\nOwner Review\nOwner Rejected\nUAT Queued\nClient Review\nClient Rejected\nClient Approved\nClosed`
- `task_type` options (exact, PRD section 2):
  `Bug\nPrint Format\nReport\nWorkflow Customization\nIntegration\nNew Feature\nTraining`
- Every whitelisted read API in this plan enforces a permission check on the record it's scoped by (`Customer` or `Task`) before returning data — Phase 3 will layer proper client-scoping on top via `has_permission`, but nothing in this plan should be reachable by a user with zero standing permission on the underlying record.

---

### Task 1: Test site

**Files:** none (bench/site-level only, nothing in the app repo).

**Interfaces:**
- Produces: a running site `project-test.localhost` with `frappe`, `erpnext`, `ob_projects` installed, used by every later task's `run-tests` step.

- [ ] **Step 1: Create the test site**

```bash
cd /workspace/development/project-bench
bench new-site --db-root-password 123 --admin-password admin --mariadb-user-host-login-scope=% project-test.localhost
```

- [ ] **Step 2: Install erpnext and ob_projects on it**

```bash
bench --site project-test.localhost install-app erpnext
bench --site project-test.localhost install-app ob_projects
```

- [ ] **Step 3: Verify**

```bash
bench --site project-test.localhost list-apps
```

Expected: three lines — `frappe`, `erpnext`, `ob_projects`.

---

### Task 2: Task Cycle Log doctype

**Files:**
- Create: `ob_projects/ob_projects/ob_projects/doctype/task_cycle_log/task_cycle_log.json`
- Create: `ob_projects/ob_projects/ob_projects/doctype/task_cycle_log/__init__.py`
- Create: `ob_projects/ob_projects/ob_projects/doctype/task_cycle_log/task_cycle_log.py`
- Test: `ob_projects/ob_projects/ob_projects/doctype/task_cycle_log/test_task_cycle_log.py`

**Interfaces:**
- Produces: doctype `Task Cycle Log` with fields `task` (Link Task), `from_status` (Select), `to_status` (Select), `actor` (Link User), `actor_role` (Select: `Team Member`/`Project Owner`/`Client`), `reason` (Small Text), `timestamp` (Datetime). Consumed by Task 10 (`get_cycle_log`) and by the Phase 2 `transition_task` engine (not part of this plan).

- [ ] **Step 1: Write the failing test**

```python
import frappe
from frappe.tests import IntegrationTestCase


class TestTaskCycleLog(IntegrationTestCase):
	def test_create_cycle_log_entry(self):
		project = frappe.get_doc(
			doctype="Project", project_name="TCL Test Project"
		).insert()
		task = frappe.get_doc(
			doctype="Task", subject="TCL Test Task", project=project.name
		).insert()

		log = frappe.get_doc(
			doctype="Task Cycle Log",
			task=task.name,
			to_status="Assigned",
			actor=frappe.session.user,
			actor_role="Team Member",
		).insert()

		self.assertTrue(log.name.startswith("TCL-"))
		self.assertEqual(log.task, task.name)
		self.assertEqual(log.to_status, "Assigned")
```

- [ ] **Step 2: Run test to verify it fails**

```bash
bench --site project-test.localhost run-tests --module ob_projects.ob_projects.doctype.task_cycle_log.test_task_cycle_log
```

Expected: FAIL — `frappe.exceptions.DoesNotExistError: DocType Task Cycle Log not found` (the module path itself won't be found either, since the doctype folder doesn't exist yet).

- [ ] **Step 3: Write the doctype JSON**

```json
{
    "name": "Task Cycle Log",
    "module": "OB Projects",
    "doctype": "DocType",
    "engine": "InnoDB",
    "autoname": "format:TCL-{#####}",
    "naming_rule": "Expression",
    "sort_field": "timestamp",
    "sort_order": "DESC",
    "fields": [
        {
            "fieldname": "task",
            "fieldtype": "Link",
            "label": "Task",
            "options": "Task",
            "reqd": 1,
            "in_list_view": 1
        },
        {
            "fieldname": "from_status",
            "fieldtype": "Select",
            "label": "From Status",
            "options": "\nCreated\nAssigned\nIn Progress\nSubmitted for Review\nOwner Review\nOwner Rejected\nUAT Queued\nClient Review\nClient Rejected\nClient Approved\nClosed",
            "in_list_view": 1
        },
        {
            "fieldname": "to_status",
            "fieldtype": "Select",
            "label": "To Status",
            "options": "Created\nAssigned\nIn Progress\nSubmitted for Review\nOwner Review\nOwner Rejected\nUAT Queued\nClient Review\nClient Rejected\nClient Approved\nClosed",
            "reqd": 1,
            "in_list_view": 1
        },
        {
            "fieldname": "actor",
            "fieldtype": "Link",
            "label": "Actor",
            "options": "User",
            "reqd": 1,
            "in_list_view": 1
        },
        {
            "fieldname": "actor_role",
            "fieldtype": "Select",
            "label": "Actor Role",
            "options": "Team Member\nProject Owner\nClient",
            "reqd": 1
        },
        {
            "fieldname": "reason",
            "fieldtype": "Small Text",
            "label": "Reason"
        },
        {
            "fieldname": "timestamp",
            "fieldtype": "Datetime",
            "label": "Timestamp",
            "default": "Now",
            "reqd": 1
        }
    ],
    "permissions": [
        {
            "role": "System Manager",
            "read": 1,
            "write": 1,
            "create": 1,
            "delete": 1
        },
        {
            "role": "All",
            "read": 1
        }
    ]
}
```

Note: `from_status` allows a blank option (leading `\n`) because the very first transition on a task (Created has no prior state) has nothing to log as "from".

- [ ] **Step 4: Create the empty `__init__.py`**

```python
```

(empty file)

- [ ] **Step 5: Create the controller**

```python
import frappe
from frappe.model.document import Document


class TaskCycleLog(Document):
	pass
```

- [ ] **Step 6: Migrate the test site**

```bash
bench --site project-test.localhost migrate
```

Expected: migrate completes with no errors; `Task Cycle Log` appears in the DocType list.

- [ ] **Step 7: Run test to verify it passes**

```bash
bench --site project-test.localhost run-tests --module ob_projects.ob_projects.doctype.task_cycle_log.test_task_cycle_log -v
```

Expected: PASS (1 test).

- [ ] **Step 8: Commit**

```bash
git add ob_projects/ob_projects/ob_projects/doctype/task_cycle_log/
git commit -m "feat: add Task Cycle Log doctype"
```

---

### Task 3: Task Checklist Item doctype (child table)

**Files:**
- Create: `ob_projects/ob_projects/ob_projects/doctype/task_checklist_item/task_checklist_item.json`
- Create: `ob_projects/ob_projects/ob_projects/doctype/task_checklist_item/__init__.py`
- Create: `ob_projects/ob_projects/ob_projects/doctype/task_checklist_item/task_checklist_item.py`
- Test: `ob_projects/ob_projects/ob_projects/doctype/task_checklist_item/test_task_checklist_item.py`

**Interfaces:**
- Produces: child doctype `Task Checklist Item` with fields `label` (Data, reqd), `is_complete` (Check, default 0). Consumed by Task 5, which adds a `checklist_items` Table field on `Task` pointing at it.
- Note: `idx` (row order) is automatic on every child table row — do not add it as a field.

- [ ] **Step 1: Write the failing test**

Child tables can't be inserted standalone (no permissions, and Frappe requires a `parenttype`/`parent`/`parentfield`), so the test exercises it exactly as it will actually be used: as a row on another document. Since the `checklist_items` field on `Task` doesn't exist until Task 5, this test uses a bare `frappe.get_doc` with `parenttype`/`parentfield` set manually against `ToDo` (a core doctype with no child tables of its own, used here purely as a throwaway parent) to prove the child doctype itself is structurally valid before it's wired to `Task`:

```python
import frappe
from frappe.tests import IntegrationTestCase


class TestTaskChecklistItem(IntegrationTestCase):
	def test_row_shape(self):
		row = frappe.get_doc(
			doctype="Task Checklist Item",
			label="Confirm client sign-off",
			is_complete=0,
		)
		row.parenttype = "ToDo"
		row.parentfield = "checklist_items"
		self.assertEqual(row.label, "Confirm client sign-off")
		self.assertEqual(row.is_complete, 0)
```

- [ ] **Step 2: Run test to verify it fails**

```bash
bench --site project-test.localhost run-tests --module ob_projects.ob_projects.doctype.task_checklist_item.test_task_checklist_item
```

Expected: FAIL — `frappe.exceptions.DoesNotExistError: DocType Task Checklist Item not found`.

- [ ] **Step 3: Write the doctype JSON**

```json
{
    "name": "Task Checklist Item",
    "module": "OB Projects",
    "doctype": "DocType",
    "engine": "InnoDB",
    "istable": 1,
    "fields": [
        {
            "fieldname": "label",
            "fieldtype": "Data",
            "label": "Label",
            "reqd": 1,
            "in_list_view": 1
        },
        {
            "fieldname": "is_complete",
            "fieldtype": "Check",
            "label": "Complete",
            "default": "0",
            "in_list_view": 1
        }
    ]
}
```

- [ ] **Step 4: Create the empty `__init__.py`**

```python
```

(empty file)

- [ ] **Step 5: Create the controller**

```python
import frappe
from frappe.model.document import Document


class TaskChecklistItem(Document):
	pass
```

- [ ] **Step 6: Migrate the test site**

```bash
bench --site project-test.localhost migrate
```

Expected: no errors; `Task Checklist Item` appears in the DocType list with "Is child table" checked.

- [ ] **Step 7: Run test to verify it passes**

```bash
bench --site project-test.localhost run-tests --module ob_projects.ob_projects.doctype.task_checklist_item.test_task_checklist_item -v
```

Expected: PASS (1 test).

- [ ] **Step 8: Commit**

```bash
git add ob_projects/ob_projects/ob_projects/doctype/task_checklist_item/
git commit -m "feat: add Task Checklist Item child doctype"
```

---

### Task 4: Client UAT Queue doctype

**Files:**
- Create: `ob_projects/ob_projects/ob_projects/doctype/client_uat_queue/client_uat_queue.json`
- Create: `ob_projects/ob_projects/ob_projects/doctype/client_uat_queue/__init__.py`
- Create: `ob_projects/ob_projects/ob_projects/doctype/client_uat_queue/client_uat_queue.py`
- Test: `ob_projects/ob_projects/ob_projects/doctype/client_uat_queue/test_client_uat_queue.py`

**Interfaces:**
- Produces: doctype `Client UAT Queue` with fields `project` (Link Project), `customer` (Link Customer), `task` (Link Task), `approved_by` (Link User), `approved_on` (Datetime), `client_decision` (Select: `Pending`/`Approved`/`Rejected`, default `Pending`), `client_comment` (Small Text). Consumed by Task 9 (`get_uat_queue`).

- [ ] **Step 1: Write the failing test**

```python
import frappe
from frappe.tests import IntegrationTestCase


class TestClientUATQueue(IntegrationTestCase):
	def test_create_uat_queue_entry(self):
		customer = frappe.get_doc(
			doctype="Customer", customer_name="UAT Test Customer", customer_type="Company"
		).insert()
		project = frappe.get_doc(
			doctype="Project", project_name="UAT Test Project", customer=customer.name
		).insert()
		task = frappe.get_doc(
			doctype="Task", subject="UAT Test Task", project=project.name
		).insert()

		entry = frappe.get_doc(
			doctype="Client UAT Queue",
			project=project.name,
			customer=customer.name,
			task=task.name,
		).insert()

		self.assertTrue(entry.name.startswith("UAT-"))
		self.assertEqual(entry.client_decision, "Pending")
```

- [ ] **Step 2: Run test to verify it fails**

```bash
bench --site project-test.localhost run-tests --module ob_projects.ob_projects.doctype.client_uat_queue.test_client_uat_queue
```

Expected: FAIL — `frappe.exceptions.DoesNotExistError: DocType Client UAT Queue not found`.

- [ ] **Step 3: Write the doctype JSON**

```json
{
    "name": "Client UAT Queue",
    "module": "OB Projects",
    "doctype": "DocType",
    "engine": "InnoDB",
    "autoname": "format:UAT-{#####}",
    "naming_rule": "Expression",
    "sort_field": "creation",
    "sort_order": "DESC",
    "fields": [
        {
            "fieldname": "project",
            "fieldtype": "Link",
            "label": "Project",
            "options": "Project",
            "reqd": 1,
            "in_list_view": 1
        },
        {
            "fieldname": "customer",
            "fieldtype": "Link",
            "label": "Customer",
            "options": "Customer",
            "reqd": 1,
            "in_list_view": 1
        },
        {
            "fieldname": "task",
            "fieldtype": "Link",
            "label": "Task",
            "options": "Task",
            "reqd": 1,
            "in_list_view": 1
        },
        {
            "fieldname": "client_decision",
            "fieldtype": "Select",
            "label": "Client Decision",
            "options": "Pending\nApproved\nRejected",
            "default": "Pending",
            "in_list_view": 1
        },
        {
            "fieldname": "approved_by",
            "fieldtype": "Link",
            "label": "Approved By",
            "options": "User"
        },
        {
            "fieldname": "approved_on",
            "fieldtype": "Datetime",
            "label": "Approved On"
        },
        {
            "fieldname": "client_comment",
            "fieldtype": "Small Text",
            "label": "Client Comment"
        }
    ],
    "permissions": [
        {
            "role": "System Manager",
            "read": 1,
            "write": 1,
            "create": 1,
            "delete": 1
        },
        {
            "role": "All",
            "read": 1
        }
    ]
}
```

- [ ] **Step 4: Create the empty `__init__.py`**

```python
```

(empty file)

- [ ] **Step 5: Create the controller**

```python
import frappe
from frappe.model.document import Document


class ClientUATQueue(Document):
	pass
```

- [ ] **Step 6: Migrate the test site**

```bash
bench --site project-test.localhost migrate
```

Expected: no errors; `Client UAT Queue` appears in the DocType list.

- [ ] **Step 7: Run test to verify it passes**

```bash
bench --site project-test.localhost run-tests --module ob_projects.ob_projects.doctype.client_uat_queue.test_client_uat_queue -v
```

Expected: PASS (1 test).

- [ ] **Step 8: Commit**

```bash
git add ob_projects/ob_projects/ob_projects/doctype/client_uat_queue/
git commit -m "feat: add Client UAT Queue doctype"
```

---

### Task 5: Custom fields on Task, Project, Customer

**Files:**
- Create: `ob_projects/custom_fields.py`
- Create: `ob_projects/install.py`
- Create: `ob_projects/patches/v0_0/__init__.py`
- Create: `ob_projects/patches/v0_0/add_custom_fields.py`
- Modify: `ob_projects/hooks.py` (add `after_install` line)
- Modify: `ob_projects/patches.txt` (add patch under `[post_model_sync]`)
- Test: `ob_projects/tests/test_custom_fields.py`

**Interfaces:**
- Consumes: `Task Checklist Item` (Task 3) as the `options` value of the `checklist_items` Table field.
- Produces: function `ob_projects.custom_fields.get_custom_fields() -> dict[str, list[dict]]`, called by both `install.after_install` and the patch — this is the single source of truth for every custom field in this plan. Later phases (e.g. Phase 5 adding a "planned_slot_color" field, hypothetically) would extend this same dict rather than creating a second mechanism.
- Depends on Tasks 2, 3, 4 only insofar as the doctypes they reference (`Task Checklist Item`) must already exist on the site — run this task after Tasks 2-4 are migrated in.

- [ ] **Step 1: Write the failing test**

```python
import frappe
from frappe.tests import IntegrationTestCase


class TestCustomFields(IntegrationTestCase):
	def test_task_custom_fields_exist(self):
		meta = frappe.get_meta("Task")
		for fieldname in (
			"project_owner",
			"cycle_status",
			"bounce_count",
			"last_rejection_reason",
			"last_rejection_by",
			"needs_clarification",
			"planned_date",
			"planned_start",
			"planned_end",
			"context_module",
			"context_doctype",
			"context_record",
			"task_type",
			"checklist_items",
		):
			self.assertTrue(meta.has_field(fieldname), f"Task missing field {fieldname}")

	def test_project_and_customer_custom_fields_exist(self):
		self.assertTrue(frappe.get_meta("Project").has_field("delivery_stage"))
		self.assertTrue(frappe.get_meta("Project").has_field("project_owner"))
		self.assertTrue(frappe.get_meta("Customer").has_field("short_name"))

	def test_task_cycle_status_defaults_to_created(self):
		project = frappe.get_doc(
			doctype="Project", project_name="Custom Field Test Project"
		).insert()
		task = frappe.get_doc(
			doctype="Task", subject="Custom Field Test Task", project=project.name
		).insert()
		self.assertEqual(task.cycle_status, "Created")
```

- [ ] **Step 2: Run test to verify it fails**

```bash
bench --site project-test.localhost run-tests --module ob_projects.tests.test_custom_fields
```

Expected: FAIL — `AssertionError: Task missing field project_owner` (none of the custom fields exist yet).

- [ ] **Step 3: Write `custom_fields.py`**

```python
def get_custom_fields():
	return {
		"Task": [
			{
				"fieldname": "project_owner",
				"label": "Project Owner",
				"fieldtype": "Link",
				"options": "User",
				"insert_after": "description",
			},
			{
				"fieldname": "cycle_status",
				"label": "Cycle Status",
				"fieldtype": "Select",
				"options": (
					"Created\nAssigned\nIn Progress\nSubmitted for Review\n"
					"Owner Review\nOwner Rejected\nUAT Queued\nClient Review\n"
					"Client Rejected\nClient Approved\nClosed"
				),
				"default": "Created",
				"insert_after": "project_owner",
				"in_standard_filter": 1,
			},
			{
				"fieldname": "bounce_count",
				"label": "Bounce Count",
				"fieldtype": "Int",
				"default": "0",
				"read_only": 1,
				"insert_after": "cycle_status",
			},
			{
				"fieldname": "last_rejection_reason",
				"label": "Last Rejection Reason",
				"fieldtype": "Small Text",
				"read_only": 1,
				"insert_after": "bounce_count",
			},
			{
				"fieldname": "last_rejection_by",
				"label": "Last Rejection By",
				"fieldtype": "Link",
				"options": "User",
				"read_only": 1,
				"insert_after": "last_rejection_reason",
			},
			{
				"fieldname": "needs_clarification",
				"label": "Needs Clarification",
				"fieldtype": "Check",
				"default": "0",
				"read_only": 1,
				"insert_after": "last_rejection_by",
			},
			{
				"fieldname": "planned_date",
				"label": "Planned Date",
				"fieldtype": "Date",
				"insert_after": "needs_clarification",
			},
			{
				"fieldname": "planned_start",
				"label": "Planned Start",
				"fieldtype": "Datetime",
				"insert_after": "planned_date",
			},
			{
				"fieldname": "planned_end",
				"label": "Planned End",
				"fieldtype": "Datetime",
				"insert_after": "planned_start",
			},
			{
				"fieldname": "context_module",
				"label": "Context Module",
				"fieldtype": "Link",
				"options": "Module Def",
				"insert_after": "planned_end",
			},
			{
				"fieldname": "context_doctype",
				"label": "Context DocType",
				"fieldtype": "Link",
				"options": "DocType",
				"insert_after": "context_module",
			},
			{
				"fieldname": "context_record",
				"label": "Context Record",
				"fieldtype": "Dynamic Link",
				"options": "context_doctype",
				"insert_after": "context_doctype",
			},
			{
				"fieldname": "task_type",
				"label": "Task Type",
				"fieldtype": "Select",
				"options": (
					"Bug\nPrint Format\nReport\nWorkflow Customization\n"
					"Integration\nNew Feature\nTraining"
				),
				"insert_after": "context_record",
				"in_standard_filter": 1,
			},
			{
				"fieldname": "checklist_items",
				"label": "Checklist",
				"fieldtype": "Table",
				"options": "Task Checklist Item",
				"insert_after": "task_type",
			},
		],
		"Project": [
			{
				"fieldname": "delivery_stage",
				"label": "Delivery Stage",
				"fieldtype": "Select",
				"options": "Onboarding\nKickoff\nIn Delivery\nUAT\nGo-Live\nClosed",
				"default": "Onboarding",
				"insert_after": "project_name",
				"in_standard_filter": 1,
			},
			{
				"fieldname": "project_owner",
				"label": "Project Owner",
				"fieldtype": "Link",
				"options": "User",
				"insert_after": "delivery_stage",
			},
		],
		"Customer": [
			{
				"fieldname": "short_name",
				"label": "Short Name",
				"fieldtype": "Data",
				"insert_after": "customer_name",
			},
		],
	}
```

- [ ] **Step 4: Write `install.py`**

```python
import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

from ob_projects.custom_fields import get_custom_fields


def after_install():
	create_custom_fields(get_custom_fields(), update=True)
```

- [ ] **Step 5: Write the patch module (for the already-installed dev site)**

```python
import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

from ob_projects.custom_fields import get_custom_fields


def execute():
	create_custom_fields(get_custom_fields(), update=True)
```

Create the empty `ob_projects/patches/v0_0/__init__.py` alongside it (empty file).

- [ ] **Step 6: Register the patch**

Edit `ob_projects/patches.txt`:

```
[pre_model_sync]
# Patches added in this section will be executed before doctypes are migrated
# Read docs to understand patches: https://frappeframework.com/docs/v14/user/en/database-migrations

[post_model_sync]
# Patches added in this section will be executed after doctypes are migrated
ob_projects.patches.v0_0.add_custom_fields
```

- [ ] **Step 7: Register the `after_install` hook**

In `ob_projects/hooks.py`, replace the commented-out line:

```python
# before_install = "ob_projects.install.before_install"
# after_install = "ob_projects.install.after_install"
```

with:

```python
after_install = "ob_projects.install.after_install"
```

- [ ] **Step 8: Migrate the test site (runs the patch)**

```bash
bench --site project-test.localhost migrate
```

Expected: no errors; patch `ob_projects.patches.v0_0.add_custom_fields` listed as executed in the migrate output.

- [ ] **Step 9: Run test to verify it passes**

```bash
bench --site project-test.localhost run-tests --module ob_projects.tests.test_custom_fields -v
```

Expected: PASS (3 tests).

- [ ] **Step 10: Migrate the dev site too**

```bash
bench --site project.localhost migrate
```

Expected: no errors; same patch executes on the site the team will actually use day-to-day.

- [ ] **Step 11: Commit**

```bash
git add ob_projects/custom_fields.py ob_projects/install.py ob_projects/patches/v0_0/ ob_projects/patches.txt ob_projects/hooks.py ob_projects/tests/test_custom_fields.py
git commit -m "feat: add custom fields on Task, Project, Customer"
```

---

### Task 6: `get_client_board` API

**Files:**
- Create: `ob_projects/api/__init__.py`
- Create: `ob_projects/api/boards.py`
- Test: `ob_projects/tests/test_api_boards.py`

**Interfaces:**
- Consumes: `Task.cycle_status`, `Task.bounce_count`, `Task.task_type`, `Task.context_module/context_doctype/context_record` (Task 5); `Project.customer` (native ERPNext field, no dependency on this plan).
- Produces: `ob_projects.api.boards.get_client_board(customer: str) -> list[dict]`, whitelisted.
- Depends on Task 5 (custom fields must exist to be selected).

- [ ] **Step 1: Create `ob_projects/api/__init__.py`**

```python
```

(empty file)

- [ ] **Step 2: Write the failing test**

```python
import frappe
from frappe.tests import IntegrationTestCase

from ob_projects.api.boards import get_client_board


class TestBoardAPIs(IntegrationTestCase):
	def test_returns_tasks_for_customers_projects_only(self):
		customer = frappe.get_doc(
			doctype="Customer", customer_name="Board Test Customer", customer_type="Company"
		).insert()
		other_customer = frappe.get_doc(
			doctype="Customer", customer_name="Other Board Customer", customer_type="Company"
		).insert()

		project = frappe.get_doc(
			doctype="Project", project_name="Board Test Project", customer=customer.name
		).insert()
		other_project = frappe.get_doc(
			doctype="Project", project_name="Other Board Project", customer=other_customer.name
		).insert()

		task = frappe.get_doc(
			doctype="Task", subject="Board Test Task", project=project.name
		).insert()
		frappe.get_doc(
			doctype="Task", subject="Other Board Task", project=other_project.name
		).insert()

		result = get_client_board(customer=customer.name)

		names = [row["name"] for row in result]
		self.assertIn(task.name, names)
		self.assertEqual(len(result), 1)

	def test_returns_empty_list_when_customer_has_no_projects(self):
		customer = frappe.get_doc(
			doctype="Customer", customer_name="No Project Customer", customer_type="Company"
		).insert()
		self.assertEqual(get_client_board(customer=customer.name), [])
```

- [ ] **Step 3: Run test to verify it fails**

```bash
bench --site project-test.localhost run-tests --module ob_projects.tests.test_api_boards
```

Expected: FAIL — `ImportError: cannot import name 'get_client_board'`.

- [ ] **Step 4: Write the implementation**

```python
import frappe


@frappe.whitelist()
def get_client_board(customer):
	if not frappe.has_permission("Customer", "read", customer):
		frappe.throw("Not permitted", frappe.PermissionError)

	project_names = frappe.get_all("Project", filters={"customer": customer}, pluck="name")
	if not project_names:
		return []

	return frappe.get_all(
		"Task",
		filters={"project": ["in", project_names]},
		fields=[
			"name",
			"subject",
			"project",
			"cycle_status",
			"bounce_count",
			"exp_end_date",
			"task_type",
			"context_module",
			"context_doctype",
			"context_record",
		],
		order_by="modified desc",
	)
```

- [ ] **Step 5: Run test to verify it passes**

```bash
bench --site project-test.localhost run-tests --module ob_projects.tests.test_api_boards -v
```

Expected: PASS (2 tests).

- [ ] **Step 6: Commit**

```bash
git add ob_projects/api/
git commit -m "feat: add get_client_board API"
```

---

### Task 7: `get_resource_board` API

**Files:**
- Modify: `ob_projects/api/boards.py`
- Modify: `ob_projects/tests/test_api_boards.py`

**Interfaces:**
- Consumes: core `ToDo` doctype (`reference_type`, `reference_name`, `allocated_to`, `status`) — Frappe's actual assignment backing store, used instead of string-matching the `_assign` JSON field.
- Produces: `ob_projects.api.boards.get_resource_board(user: str | None = None) -> list[dict]`, whitelisted.
- Independent of Task 6 — can be built in parallel by a different worker once Task 5 is done.

- [ ] **Step 1: Write the failing test (append to the same test file)**

```python
	def test_returns_only_tasks_assigned_to_user(self):
		from frappe.desk.form.assign_to import add as assign_to

		project = frappe.get_doc(
			doctype="Project", project_name="Resource Board Test Project"
		).insert()
		task = frappe.get_doc(
			doctype="Task", subject="Resource Board Test Task", project=project.name
		).insert()
		unassigned_task = frappe.get_doc(
			doctype="Task", subject="Unassigned Resource Task", project=project.name
		).insert()

		assign_to({"doctype": "Task", "name": task.name, "assign_to": [frappe.session.user]})

		result = get_resource_board(user=frappe.session.user)
		names = [row["name"] for row in result]

		self.assertIn(task.name, names)
		self.assertNotIn(unassigned_task.name, names)
```

Add `get_resource_board` to the existing import line at the top of the file:

```python
from ob_projects.api.boards import get_client_board, get_resource_board
```

- [ ] **Step 2: Run test to verify it fails**

```bash
bench --site project-test.localhost run-tests --module ob_projects.tests.test_api_boards --test test_returns_only_tasks_assigned_to_user
```

Expected: FAIL — `ImportError: cannot import name 'get_resource_board'`.

- [ ] **Step 3: Write the implementation (append to `ob_projects/api/boards.py`)**

```python
@frappe.whitelist()
def get_resource_board(user=None):
	user = user or frappe.session.user

	task_names = frappe.get_all(
		"ToDo",
		filters={"reference_type": "Task", "allocated_to": user, "status": "Open"},
		pluck="reference_name",
	)
	if not task_names:
		return []

	return frappe.get_all(
		"Task",
		filters={"name": ["in", task_names]},
		fields=[
			"name",
			"subject",
			"project",
			"cycle_status",
			"bounce_count",
			"exp_end_date",
			"task_type",
			"planned_date",
		],
		order_by="planned_date asc, exp_end_date asc",
	)
```

- [ ] **Step 4: Run test to verify it passes**

```bash
bench --site project-test.localhost run-tests --module ob_projects.tests.test_api_boards -v
```

Expected: PASS (3 tests — the 2 from Task 6 plus this one).

- [ ] **Step 5: Commit**

```bash
git add ob_projects/api/boards.py ob_projects/tests/test_api_boards.py
git commit -m "feat: add get_resource_board API"
```

---

### Task 8: `get_owner_queue` API

**Files:**
- Modify: `ob_projects/api/boards.py`
- Modify: `ob_projects/tests/test_api_boards.py`

**Interfaces:**
- Produces: `ob_projects.api.boards.get_owner_queue(project_owner: str | None = None) -> list[dict]`, whitelisted.
- Independent of Tasks 6-7 — parallelizable.

- [ ] **Step 1: Write the failing test (append to the test file, update the import line to include `get_owner_queue`)**

```python
	def test_owner_queue_only_shows_pending_review_states(self):
		project = frappe.get_doc(
			doctype="Project", project_name="Owner Queue Test Project"
		).insert()
		pending_task = frappe.get_doc(
			doctype="Task",
			subject="Owner Queue Pending Task",
			project=project.name,
			project_owner=frappe.session.user,
			cycle_status="Submitted for Review",
		).insert()
		closed_task = frappe.get_doc(
			doctype="Task",
			subject="Owner Queue Closed Task",
			project=project.name,
			project_owner=frappe.session.user,
			cycle_status="Closed",
		).insert()

		result = get_owner_queue(project_owner=frappe.session.user)
		names = [row["name"] for row in result]

		self.assertIn(pending_task.name, names)
		self.assertNotIn(closed_task.name, names)
```

- [ ] **Step 2: Run test to verify it fails**

```bash
bench --site project-test.localhost run-tests --module ob_projects.tests.test_api_boards --test test_owner_queue_only_shows_pending_review_states
```

Expected: FAIL — `ImportError: cannot import name 'get_owner_queue'`.

- [ ] **Step 3: Write the implementation (append to `ob_projects/api/boards.py`)**

```python
@frappe.whitelist()
def get_owner_queue(project_owner=None):
	project_owner = project_owner or frappe.session.user

	return frappe.get_all(
		"Task",
		filters={
			"project_owner": project_owner,
			"cycle_status": ["in", ["Submitted for Review", "Owner Review"]],
		},
		fields=[
			"name",
			"subject",
			"project",
			"cycle_status",
			"bounce_count",
			"last_rejection_reason",
			"exp_end_date",
		],
		order_by="bounce_count desc, modified asc",
	)
```

- [ ] **Step 4: Run test to verify it passes**

```bash
bench --site project-test.localhost run-tests --module ob_projects.tests.test_api_boards -v
```

Expected: PASS (4 tests).

- [ ] **Step 5: Commit**

```bash
git add ob_projects/api/boards.py ob_projects/tests/test_api_boards.py
git commit -m "feat: add get_owner_queue API"
```

---

### Task 9: `get_uat_queue` API

**Files:**
- Modify: `ob_projects/api/boards.py`
- Modify: `ob_projects/tests/test_api_boards.py`

**Interfaces:**
- Consumes: `Client UAT Queue` doctype (Task 4).
- Produces: `ob_projects.api.boards.get_uat_queue(customer: str) -> list[dict]`, whitelisted.
- Independent of Tasks 6-8 — parallelizable (only hard dependency is Task 4).

- [ ] **Step 1: Write the failing test (append to the test file, update the import line to include `get_uat_queue`)**

```python
	def test_uat_queue_only_shows_pending_entries(self):
		customer = frappe.get_doc(
			doctype="Customer", customer_name="UAT Queue Test Customer", customer_type="Company"
		).insert()
		project = frappe.get_doc(
			doctype="Project", project_name="UAT Queue Test Project", customer=customer.name
		).insert()
		task = frappe.get_doc(
			doctype="Task", subject="UAT Queue Test Task", project=project.name
		).insert()

		pending_entry = frappe.get_doc(
			doctype="Client UAT Queue",
			project=project.name,
			customer=customer.name,
			task=task.name,
		).insert()
		approved_entry = frappe.get_doc(
			doctype="Client UAT Queue",
			project=project.name,
			customer=customer.name,
			task=task.name,
			client_decision="Approved",
		).insert()

		result = get_uat_queue(customer=customer.name)
		names = [row["name"] for row in result]

		self.assertIn(pending_entry.name, names)
		self.assertNotIn(approved_entry.name, names)
```

- [ ] **Step 2: Run test to verify it fails**

```bash
bench --site project-test.localhost run-tests --module ob_projects.tests.test_api_boards --test test_uat_queue_only_shows_pending_entries
```

Expected: FAIL — `ImportError: cannot import name 'get_uat_queue'`.

- [ ] **Step 3: Write the implementation (append to `ob_projects/api/boards.py`)**

```python
@frappe.whitelist()
def get_uat_queue(customer):
	if not frappe.has_permission("Customer", "read", customer):
		frappe.throw("Not permitted", frappe.PermissionError)

	return frappe.get_all(
		"Client UAT Queue",
		filters={"customer": customer, "client_decision": "Pending"},
		fields=["name", "project", "task", "client_decision"],
		order_by="creation asc",
	)
```

- [ ] **Step 4: Run test to verify it passes**

```bash
bench --site project-test.localhost run-tests --module ob_projects.tests.test_api_boards -v
```

Expected: PASS (5 tests).

- [ ] **Step 5: Commit**

```bash
git add ob_projects/api/boards.py ob_projects/tests/test_api_boards.py
git commit -m "feat: add get_uat_queue API"
```

---

### Task 10: `get_cycle_log` API

**Files:**
- Modify: `ob_projects/api/boards.py`
- Modify: `ob_projects/tests/test_api_boards.py`

**Interfaces:**
- Consumes: `Task Cycle Log` doctype (Task 2).
- Produces: `ob_projects.api.boards.get_cycle_log(task_name: str) -> list[dict]`, whitelisted.
- Independent of Tasks 6-9 — parallelizable (only hard dependency is Task 2).

- [ ] **Step 1: Write the failing test (append to the test file, update the import line to include `get_cycle_log`)**

```python
	def test_cycle_log_ordered_oldest_first(self):
		project = frappe.get_doc(
			doctype="Project", project_name="Cycle Log Test Project"
		).insert()
		task = frappe.get_doc(
			doctype="Task", subject="Cycle Log Test Task", project=project.name
		).insert()

		first = frappe.get_doc(
			doctype="Task Cycle Log",
			task=task.name,
			to_status="Assigned",
			actor=frappe.session.user,
			actor_role="Team Member",
			timestamp="2026-01-01 09:00:00",
		).insert()
		second = frappe.get_doc(
			doctype="Task Cycle Log",
			task=task.name,
			from_status="Assigned",
			to_status="In Progress",
			actor=frappe.session.user,
			actor_role="Team Member",
			timestamp="2026-01-01 10:00:00",
		).insert()

		result = get_cycle_log(task_name=task.name)

		self.assertEqual([row["name"] for row in result], [first.name, second.name])
```

- [ ] **Step 2: Run test to verify it fails**

```bash
bench --site project-test.localhost run-tests --module ob_projects.tests.test_api_boards --test test_cycle_log_ordered_oldest_first
```

Expected: FAIL — `ImportError: cannot import name 'get_cycle_log'`.

- [ ] **Step 3: Write the implementation (append to `ob_projects/api/boards.py`)**

```python
@frappe.whitelist()
def get_cycle_log(task_name):
	if not frappe.has_permission("Task", "read", task_name):
		frappe.throw("Not permitted", frappe.PermissionError)

	return frappe.get_all(
		"Task Cycle Log",
		filters={"task": task_name},
		fields=["name", "from_status", "to_status", "actor", "actor_role", "reason", "timestamp"],
		order_by="timestamp asc",
	)
```

- [ ] **Step 4: Run test to verify it passes**

```bash
bench --site project-test.localhost run-tests --module ob_projects.tests.test_api_boards -v
```

Expected: PASS (6 tests).

- [ ] **Step 5: Commit**

```bash
git add ob_projects/api/boards.py ob_projects/tests/test_api_boards.py
git commit -m "feat: add get_cycle_log API"
```

---

## Plan self-review notes

- **Spec/PRD coverage:** all 4 Phase-1 doctypes (Client UAT Queue, Task Cycle Log, Task Checklist Item, plus the 3 doctypes' fields) and all 3 Phase-1 custom-field targets (Task, Project, Customer) have a task. All 5 read-only APIs the PRD scopes to "aggregation, no lifecycle writes" (`get_client_board`, `get_resource_board`, `get_owner_queue`, `get_uat_queue`, `get_cycle_log`) have a task. `transition_task`, `schedule_task`/`reschedule_task`, `quick_add_task`, `get_home_summary`, `get_my_day`, `get_standup_radar` are explicitly out of scope (later phases per PRD section 11) — not included here.
- **Parallelization:** Tasks 2, 3, 4 are mutually independent (different doctypes) and can run in parallel once Task 1 (test site) exists. Task 5 depends on Tasks 2-4 (needs `Task Checklist Item` to exist for the `checklist_items` field). Tasks 6-10 all depend on Task 5 but are mutually independent of each other — five workers can take one endpoint each in parallel.
- **Follow-up flagged in the UI spec:** `DeliveryPipeline`'s read API and the `User Streak` doctype/streak-threshold storage are intentionally not in this plan — they belong to Phase 4 and Phase 9 respectively, once we get there.
