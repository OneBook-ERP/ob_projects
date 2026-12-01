from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, today

from ob_projects.api import github, github_issues
from ob_projects.api.lifecycle import apply_transition
from ob_projects.api.tasks import get_task_detail, quick_add_task
from ob_projects.tests.test_teams import _company

# Kept before setUp swaps it for one that runs the call straight away.
QUEUE_LATER = github_issues._later


class FakeGitHub:
	"""Answers the calls the app makes, and remembers them."""

	def __init__(self, number=42):
		self.number = number
		self.calls = []
		self.assignees = []
		self.releases = []
		self.compare = []
		self.labels = []
		self.issue_labels = []
		self.graphql = {}

	def __call__(self, method, path, payload=None):
		self.calls.append((method, path, payload))
		if method == "POST" and path.endswith("/issues"):
			return {
				"number": self.number,
				"html_url": f"https://github.com/{path.split('/repos/')[1].removesuffix('/issues')}/issues/{self.number}",
				"title": payload["title"],
				"created_at": f"{add_days(today(), -2)}T04:00:00Z",
			}
		if method == "GET" and path.endswith(f"/issues/{self.number}"):
			return {"assignees": [{"login": login} for login in self.assignees]}
		if method == "GET" and path.endswith("/releases"):
			return self.releases
		if "/compare/" in path:
			return {"commits": [{"sha": sha} for sha in self.compare]}
		if method == "GET" and path.endswith("/issues/42/labels"):
			return [{"name": name} for name in self.issue_labels]
		if method == "GET" and path.endswith("/labels"):
			return [{"name": name} for name in self.labels]
		if path == "/graphql":
			return {"data": self.graphql}
		return {}

	def sent(self, method, suffix):
		return [payload for verb, path, payload in self.calls if verb == method and path.endswith(suffix)]


class TestGitHubIssues(IntegrationTestCase):
	"""Coding tasks open GitHub issues, and the issue and the task move together."""

	def setUp(self):
		frappe.set_user("Administrator")
		self.suffix = frappe.generate_hash(length=6)
		self.repository = f"OneBook-ERP/issues-{self.suffix}"
		self.coding = self._task_type(f"Build {self.suffix}", role="Development")
		self.meeting = self._task_type(f"Call {self.suffix}", role="Not counted")
		self.project = self._project()
		frappe.db.set_single_value("OB GitHub Settings", "installation_id", "123")
		frappe.cache.delete_keys("ob_github_labels")
		self.github = FakeGitHub()
		for target, replacement in (
			(github_issues, "api"),
		):
			patcher = patch.object(target, replacement, self.github)
			patcher.start()
			self.addCleanup(patcher.stop)
		# Background jobs run straight away, inside the test's transaction.
		later = patch.object(github_issues, "_later", side_effect=lambda action, **kwargs: github_issues.BACKGROUND[action](**kwargs))
		later.start()
		self.addCleanup(later.stop)

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.set_single_value("OB GitHub Settings", "installation_id", None)

	def _task_type(self, name, role):
		return frappe.get_doc(doctype="Task Type", __newname=name, ob_role=role).insert().name

	def _project(self, **values):
		project = frappe.get_doc(doctype="Project", project_name=f"Issue Project {frappe.generate_hash(length=6)}", **values)
		project.append("ob_repositories", {"repository": self.repository})
		return project.insert().name

	def _person(self, login=None):
		email = f"coder-{frappe.generate_hash(length=6)}@example.com"
		frappe.get_doc(doctype="User", email=email, first_name="Coder", send_welcome_email=0).insert(ignore_permissions=True).add_roles(
			"Projects User"
		)
		if not frappe.db.exists("Gender", "Other"):
			frappe.get_doc(doctype="Gender", gender="Other").insert(ignore_permissions=True)
		frappe.get_doc(
			doctype="Employee",
			first_name="Coder",
			gender="Other",
			date_of_birth="1990-01-01",
			date_of_joining="2024-01-01",
			company=_company(),
			status="Active",
			user_id=email,
			github_username=login,
			create_user_permission=0,
		).insert(ignore_permissions=True)
		return email

	def _task(self, task_type=None, project=None, assignee=None, **kwargs):
		return quick_add_task(
			"Totals on the invoice",
			project or self.project,
			assignee=assignee,
			task_type=task_type or self.coding,
			description="<p>Round the <b>grand total</b>.</p>",
			checklist=["Totals match the print"],
			**kwargs,
		)["name"]

	def _issue(self, task):
		return frappe.get_doc("OB GitHub Issue", {"task": task})

	def _closed_on_github(self, reason="completed", login="leo-dev"):
		github_issues.record_issue_event(
			{
				"action": "closed",
				"repository": {"full_name": self.repository},
				"issue": {"number": 42, "state_reason": reason, "closed_at": f"{today()}T05:00:00Z"},
				"sender": {"login": login},
			}
		)

	def test_a_coding_task_opens_an_issue_with_its_description_and_checklist(self):
		task = self._task()

		issue = self._issue(task)
		self.assertEqual((issue.repository, issue.number, issue.state), (self.repository, 42, "Open"))
		body = self.github.sent("POST", f"/repos/{self.repository}/issues")[0]["body"]
		self.assertIn(task, body)
		self.assertIn("**grand total**", body)
		self.assertIn("- [ ] Totals match the print", body)

	def test_only_development_work_opens_an_issue(self):
		implementation = self._task_type(f"Rollout {self.suffix}", role="Implementation")
		for task_type in (self.meeting, implementation):
			task = self._task(task_type=task_type)
			self.assertFalse(frappe.db.exists("OB GitHub Issue", {"task": task}))
		# Untyped work is not assumed to be code.
		untyped = quick_add_task("Call the client", self.project)["name"]
		self.assertFalse(frappe.db.exists("OB GitHub Issue", {"task": untyped}))
		# Anything else can still open one by hand.
		self.assertTrue(get_task_detail(task)["can_open_issue"])

	def test_no_issue_without_a_repository_or_a_connection(self):
		bare = frappe.get_doc(doctype="Project", project_name=f"No Repo {self.suffix}").insert().name
		self.assertFalse(frappe.db.exists("OB GitHub Issue", {"task": self._task(project=bare)}))

		frappe.db.set_single_value("OB GitHub Settings", "installation_id", None)
		self.assertFalse(frappe.db.exists("OB GitHub Issue", {"task": self._task()}))

	def test_the_people_on_the_task_are_assigned_by_their_github_username(self):
		coder = self._person(login="leo-dev")
		unmapped = self._person()

		self._task(assignees=[coder, unmapped])

		self.assertEqual(self.github.sent("POST", "/issues/42/assignees")[-1], {"assignees": ["leo-dev"]})

	def test_closing_the_issue_sends_the_task_for_review(self):
		coder = self._person(login="leo-dev")
		task = self._task(assignee=coder)

		self._closed_on_github()

		self.assertEqual(frappe.db.get_value("Task", task, "cycle_status"), "Submitted for Review")
		self.assertEqual(self._issue(task).state, "Closed")
		# Moved as the developer who closed it.
		self.assertEqual(
			frappe.db.get_value("Task Cycle Log", {"task": task, "to_status": "Submitted for Review"}, "actor"), coder
		)

	def test_on_work_with_no_review_closing_the_issue_finishes_the_task(self):
		project = self._project(engagement="Internal")
		task = self._task(project=project, assignee=self._person(login="leo-dev"))

		self._closed_on_github()

		self.assertEqual(frappe.db.get_value("Task", task, "cycle_status"), "Closed")

	def test_an_issue_closed_as_not_planned_leaves_the_task_alone(self):
		task = self._task(assignee=self._person())

		self._closed_on_github(reason="not_planned")

		self.assertEqual(frappe.db.get_value("Task", task, "cycle_status"), "Assigned")
		self.assertTrue(
			frappe.db.exists("Comment", {"reference_name": task, "content": ["like", "%not planned%"]})
		)

	def test_cancelling_the_task_closes_the_issue_as_not_planned(self):
		task = frappe.get_doc("Task", self._task())
		task.status = "Cancelled"
		task.save()

		self.assertEqual(self.github.sent("PATCH", "/issues/42")[-1], {"state": "closed", "state_reason": "not_planned"})
		self.assertEqual(self._issue(task.name).state, "Closed")

	def test_a_send_back_reopens_the_issue_with_the_reason(self):
		task = self._task(assignee=self._person(login="leo-dev"))
		self._closed_on_github()

		apply_transition(frappe.get_doc("Task", task), "Owner Rejected", reason="The total is still off by a rupee")

		self.assertIn("off by a rupee", self.github.sent("POST", "/issues/42/comments")[-1]["body"])
		self.assertEqual(self.github.sent("PATCH", "/issues/42")[-1], {"state": "open"})
		self.assertEqual(self._issue(task).state, "Open")

	def test_a_commit_naming_the_issue_number_lands_on_the_task(self):
		task = self._task()

		github._save_commit(
			sha=f"c{self.suffix}",
			repository=self.repository,
			branch="main",
			message="Round grand total (#42)",
			url=None,
			committed_at=f"{today()}T03:00:00Z",
			author_name="Leo",
			author_email="leo@example.com",
			github_login="leo-dev",
			pushed_at=None,
			pushed_by=None,
		)

		self.assertEqual(frappe.db.get_value("OB Git Commit", f"c{self.suffix}", "task"), task)

	def test_a_commit_on_the_issues_branch_lands_on_the_task(self):
		task = self._task()

		for sha, branch in ((f"b1{self.suffix}", "42-round-totals"), (f"b2{self.suffix}", f"{task}-totals")):
			github._save_commit(
				sha=sha, repository=self.repository, branch=branch, message="wip", url=None,
				committed_at=f"{today()}T03:00:00Z", author_name="Leo", author_email=None, github_login=None,
				pushed_at=None, pushed_by=None,
			)
			self.assertEqual(frappe.db.get_value("OB Git Commit", sha, "task"), task)

	def test_a_merged_pull_request_and_a_release_complete_the_timeline(self):
		task = self._task()
		sha = f"r{self.suffix}"
		frappe.get_doc(
			doctype="OB Git Commit", sha=sha, repository=self.repository, task=task, committed_at=f"{add_days(today(), -1)} 10:00:00"
		).insert()

		github_issues.record_pull_request(
			{
				"action": "closed",
				"repository": {"full_name": self.repository},
				"pull_request": {"number": 7, "title": "Round totals", "body": "Closes #42", "merged": True,
					"html_url": "https://github.com/x/pull/7", "created_at": f"{today()}T01:00:00Z", "merged_at": f"{today()}T02:00:00Z"},
			}
		)
		self.github.releases = [{"tag_name": "v1.1"}, {"tag_name": "v1.0"}]
		self.github.compare = [sha]
		github_issues.record_release(
			{"action": "published", "repository": {"full_name": self.repository},
				"release": {"tag_name": "v1.1", "published_at": f"{today()}T06:00:00Z"}}
		)

		timeline = get_task_detail(task)["github"]["timeline"]
		self.assertTrue(timeline["opened_on"] and timeline["first_commit_on"] and timeline["merged_on"])
		self.assertEqual(timeline["released_in"], "v1.1")

	def test_setting_a_username_claims_the_commits_it_made(self):
		frappe.get_doc(
			doctype="OB Git Commit", sha=f"u{self.suffix}", repository=self.repository, github_login=f"new-{self.suffix}",
			committed_at=f"{today()} 09:00:00",
		).insert()
		self.assertIn(f"new-{self.suffix}", [row["login"] for row in github.get_github_people()["unmatched"]])
		coder = self._person()
		employee = frappe.db.get_value("Employee", {"user_id": coder})

		github.save_github_username(employee, f"https://github.com/new-{self.suffix}")

		self.assertEqual(frappe.db.get_value("OB Git Commit", f"u{self.suffix}", "user"), coder)
		self.assertRaises(frappe.ValidationError, github.save_github_username, frappe.db.get_value("Employee", {"user_id": self._person()}), f"new-{self.suffix}")

	def test_an_app_made_before_issues_says_what_it_lacks(self):
		granted = {"permissions": {"contents": "read", "metadata": "read"}, "events": ["push", "issues", "pull_request", "release"]}
		with patch.object(github, "_app_get", return_value=granted):
			self.assertEqual(
				github.get_github_status()["missing_permissions"], ["issues", "pull_requests", "event:issue_comment"]
			)

	def test_the_background_call_is_queued_for_after_the_save(self):
		# The other tests run GitHub calls in place; this one goes through the real queue,
		# where a wrong argument to frappe.enqueue would fail the task's save.
		with patch.object(frappe, "enqueue", wraps=frappe.enqueue) as enqueue:
			QUEUE_LATER("create_issue", task="TASK-X")

		self.assertEqual(enqueue.call_args.kwargs["action"], "create_issue")

	def test_the_issue_carries_the_tasks_type_priority_size_and_module_as_labels(self):
		task = self._task(priority="High")

		created = self.github.sent("POST", f"/repos/{self.repository}/issues")[0]
		self.assertIn(f"type: {self.coding}", created["labels"])
		self.assertIn("priority: High", created["labels"])
		# Labels the repository lacked were made first.
		self.assertIn("priority: High", [label["name"] for label in self.github.sent("POST", f"/repos/{self.repository}/labels")])

		self.github.issue_labels = [f"type: {self.coding}", "priority: High", "needs-design"]
		doc = frappe.get_doc("Task", task)
		doc.priority = "Low"
		doc.save()

		# Only our own labels change; one a developer added stays.
		self.assertTrue(any(path.endswith("/labels/priority%3A%20High") for verb, path, _payload in self.github.calls if verb == "DELETE"))
		self.assertEqual(self.github.sent("POST", "/issues/42/labels")[-1], {"labels": ["priority: Low"]})

	def test_on_a_project_with_several_repositories_development_work_names_its_own(self):
		other = f"OneBook-ERP/second-{self.suffix}"
		project = frappe.get_doc("Project", self.project)
		project.append("ob_repositories", {"repository": other})
		project.save()

		self.assertRaises(frappe.ValidationError, self._task)
		self.assertRaises(frappe.ValidationError, self._task, ob_repository="OneBook-ERP/somewhere-else")
		task = self._task(ob_repository=other)
		self.assertEqual(self._issue(task).repository, other)
		# Work of other kinds does not have to say.
		self._task(task_type=self.meeting)

	def test_a_projects_only_repository_is_filled_in(self):
		self.assertEqual(frappe.db.get_value("Task", self._task(), "ob_repository"), self.repository)

	def test_every_task_needs_a_project(self):
		self.assertRaises(frappe.ValidationError, frappe.get_doc(doctype="Task", subject="Floating").insert)

	def test_a_comment_on_the_issue_shows_on_the_task_and_ours_do_not_come_back(self):
		coder = self._person(login="leo-dev")
		task = self._task()
		event = {"action": "created", "repository": {"full_name": self.repository}, "issue": {"number": 42}}

		github_issues.record_issue_comment({**event, "comment": {"body": "Needs a **rounding** rule", "user": {"login": "leo-dev", "type": "User"}, "html_url": "https://x"}})
		github_issues.record_issue_comment({**event, "comment": {"body": "From the task", "user": {"login": "app[bot]", "type": "Bot"}, "performed_via_github_app": {"id": 1}}})

		comments = frappe.get_all("Comment", filters={"reference_name": task, "comment_type": "Comment"}, fields=["content", "comment_email"])
		self.assertEqual(len(comments), 1)
		self.assertIn("<strong>rounding</strong>", comments[0].content)
		self.assertEqual(comments[0].comment_email, coder)

	def test_a_comment_on_the_task_goes_to_the_issue(self):
		from ob_projects.api.tasks import add_comment

		task = self._task()
		add_comment(task, "<p>Use banker's rounding</p>")

		self.assertIn("banker's rounding", self.github.sent("POST", "/issues/42/comments")[-1]["body"])

	def test_a_pull_request_linked_from_the_sidebar_is_found(self):
		task = self._task()
		self.github.graphql = {"repository": {"issue": {"closedByPullRequestsReferences": {"nodes": [
			{"number": 9, "url": "https://github.com/x/pull/9", "createdAt": f"{today()}T01:00:00Z", "mergedAt": f"{today()}T02:00:00Z"}
		]}}}}

		github_issues.record_issue_event({"action": "edited", "repository": {"full_name": self.repository}, "issue": {"number": 42}})

		issue = self._issue(task)
		self.assertEqual(issue.pull_request_url, "https://github.com/x/pull/9")
		self.assertTrue(issue.merged_on)

