import hashlib
import hmac
import json
from unittest.mock import MagicMock, patch

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, today
from frappe.utils.password import set_encrypted_password

from ob_projects.api import github
from ob_projects.api.tasks import get_task_detail, quick_add_task
from ob_projects.tests.test_teams import _company

SECRET = "hook-secret"


class TestGitHub(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		self.suffix = frappe.generate_hash(length=6)
		self.repository = f"OneBook-ERP/repo-{self.suffix}"
		self.project = frappe.get_doc(doctype="Project", project_name=f"Code Project {self.suffix}").insert().name
		set_encrypted_password("OB GitHub Settings", "OB GitHub Settings", SECRET, "webhook_secret")
		self.yesterday = add_days(today(), -1)

	def tearDown(self):
		frappe.set_user("Administrator")

	def _deliver(self, event, payload, secret=SECRET):
		body = json.dumps(payload).encode()
		signature = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
		request = MagicMock()
		request.get_data.return_value = body
		headers = {"X-Hub-Signature-256": signature, "X-GitHub-Event": event}
		with patch.object(frappe, "request", request, create=True), patch.object(
			frappe, "get_request_header", side_effect=lambda key, default=None: headers.get(key, default)
		):
			return github.webhook()

	def _push(self, commits, ref="refs/heads/main"):
		return {
			"ref": ref,
			"repository": {"full_name": self.repository},
			"pusher": {"name": "leo"},
			"commits": commits,
		}

	def _commit(self, sha, message, username=None, email=None):
		return {
			"id": sha,
			"message": message,
			"timestamp": f"{self.yesterday}T09:30:00Z",
			"url": f"https://github.com/{self.repository}/commit/{sha}",
			"author": {"name": "Leo", "email": email or "leo@example.com", "username": username},
		}

	def _employee(self, github_username=None):
		email = f"dev-{self.suffix}@example.com"
		frappe.get_doc(doctype="User", email=email, first_name="Dev", send_welcome_email=0).insert(ignore_permissions=True)
		if not frappe.db.exists("Gender", "Other"):
			frappe.get_doc(doctype="Gender", gender="Other").insert(ignore_permissions=True)
		frappe.get_doc(
			doctype="Employee",
			first_name="Dev",
			gender="Other",
			date_of_birth="1990-01-01",
			date_of_joining="2024-01-01",
			company=_company(),
			status="Active",
			user_id=email,
			github_username=github_username,
			create_user_permission=0,
		).insert(ignore_permissions=True)
		return email

	def test_a_signed_push_is_recorded_with_its_branch_and_pusher(self):
		sha = f"a{self.suffix}"

		self._deliver("push", self._push([self._commit(sha, "Fix totals\n\nLonger body")]))

		commit = frappe.get_doc("OB Git Commit", sha)
		self.assertEqual((commit.repository, commit.branch, commit.pushed_by), (self.repository, "main", "leo"))
		self.assertTrue(commit.pushed_at)
		# 09:30 UTC is 15:00 in India, where the site runs.
		self.assertEqual(str(commit.committed_at), f"{self.yesterday} 15:00:00")

	def test_an_unsigned_delivery_is_refused(self):
		self.assertRaises(
			frappe.AuthenticationError, self._deliver, "push", self._push([self._commit(f"b{self.suffix}", "x")]), "wrong"
		)
		self.assertFalse(frappe.db.exists("OB Git Commit", f"b{self.suffix}"))

	def test_a_commit_finds_its_author_by_github_username_or_email(self):
		user = self._employee(github_username=f"dev{self.suffix}")

		self._deliver("push", self._push([self._commit(f"c{self.suffix}", "By login", username=f"dev{self.suffix}")]))
		self._deliver("push", self._push([self._commit(f"d{self.suffix}", "By email", email=user)]))

		self.assertEqual(frappe.db.get_value("OB Git Commit", f"c{self.suffix}", "user"), user)
		self.assertEqual(frappe.db.get_value("OB Git Commit", f"d{self.suffix}", "user"), user)

	def test_a_commit_naming_a_task_shows_on_that_task(self):
		task = quick_add_task("Ledger import", self.project)["name"]

		self._deliver("push", self._push([self._commit(f"e{self.suffix}", f"{task.lower()}: import ledgers")]))

		self.assertEqual(frappe.db.get_value("OB Git Commit", f"e{self.suffix}", "task"), task)
		self.assertEqual([row.sha for row in get_task_detail(task)["commits"]], [f"e{self.suffix}"])

	def test_a_tag_push_records_nothing(self):
		self._deliver("push", self._push([self._commit(f"f{self.suffix}", "Release")], ref="refs/tags/v1"))

		self.assertFalse(frappe.db.exists("OB Git Commit", f"f{self.suffix}"))

	def test_a_project_shows_the_commits_of_the_repositories_it_lists(self):
		self._deliver("push", self._push([self._commit(f"g{self.suffix}", "Before linking")]))

		with patch.object(frappe, "enqueue"):
			code = github.save_project_repositories(self.project, frappe.as_json([f"https://github.com/{self.repository}/"]))

		self.assertEqual(code["repositories"], [self.repository])
		self.assertEqual([row.sha for row in code["commits"]], [f"g{self.suffix}"])
		self.assertTrue(code["last_push"])
		self.assertEqual(sum(week["commits"] for week in code["weeks"]), 1)

	def test_only_managers_link_repositories(self):
		user = self._employee()
		frappe.get_doc("User", user).add_roles("Projects User")
		frappe.set_user(user)

		self.assertRaises(frappe.PermissionError, github.save_project_repositories, self.project, frappe.as_json([self.repository]))

	def test_connecting_hands_github_a_manifest_and_keeps_what_comes_back(self):
		started = github.start_connection("OneBook-ERP")
		manifest = json.loads(started["manifest"])
		state = started["action"].split("state=")[1]
		self.assertTrue(started["action"].startswith("https://github.com/organizations/OneBook-ERP/settings/apps/new"))
		# Pushes, and what moves a task's issue along: its state, its pull request, its release.
		self.assertEqual(manifest["default_events"], ["push", "issues", "issue_comment", "pull_request", "release"])
		self.assertEqual(manifest["default_permissions"]["issues"], "write")
		self.assertTrue(manifest["hook_attributes"]["url"].endswith("/api/method/ob_projects.api.github.webhook"))

		conversion = MagicMock(ok=True)
		conversion.json.return_value = {
			"id": 42,
			"slug": "ob-projects-test",
			"html_url": "https://github.com/apps/ob-projects-test",
			"client_id": "Iv1.x",
			"client_secret": "client-secret",
			"webhook_secret": "new-hook-secret",
			"pem": "-----BEGIN RSA PRIVATE KEY-----\nkey\n-----END RSA PRIVATE KEY-----",
		}
		with patch.object(github.requests, "post", return_value=conversion):
			github.manifest_callback(code="abc", state=state)

		status = github.get_github_status()
		self.assertEqual((status["organization"], status["app_slug"], status["installed"]), ("OneBook-ERP", "ob-projects-test", False))
		self.assertEqual(github._secret("webhook_secret"), "new-hook-secret")
		self.assertEqual(frappe.local.response["location"], "https://github.com/apps/ob-projects-test/installations/new")

	def test_a_connection_not_started_here_is_refused(self):
		self.assertRaises(frappe.ValidationError, github.manifest_callback, code="abc", state="made-up")

	def test_history_fills_in_what_no_push_delivered(self):
		history = [
			{
				"sha": f"h{self.suffix}",
				"html_url": "https://github.com/x",
				"commit": {"message": "Older work", "author": {"name": "Leo", "email": "leo@example.com", "date": f"{self.yesterday}T04:00:00Z"}},
				"author": {"login": "leo"},
			}
		]
		frappe.db.set_single_value("OB GitHub Settings", "installation_id", "1")

		with patch.object(github, "_paged", return_value=history):
			github.sync_repositories([self.repository])

		commit = frappe.get_doc("OB Git Commit", f"h{self.suffix}")
		self.assertEqual((commit.repository, commit.github_login, commit.pushed_at), (self.repository, "leo", None))
