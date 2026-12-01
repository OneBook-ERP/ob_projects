"""Commits and pushes from GitHub, shown on the projects they belong to.

The site connects through a GitHub App it creates for itself, from a manifest:
a System Manager clicks Connect, GitHub shows the app to approve, and on the way
back the app's id, keys and webhook secret are handed over — nothing is copied
by hand. Installing the app on the organisation points its push webhook here.

A project lists its repositories; commits are kept per repository and read
through that list, so a repository can be linked, moved or shared later without
rewriting history. A commit names a task by putting its ID in the message.
"""

import hashlib
import hmac
import json
import re
import time
from datetime import datetime, timezone

import frappe
import requests
from frappe import _
from frappe.utils import add_days, get_datetime, get_url, getdate, now_datetime, today
from frappe.utils.data import convert_utc_to_system_timezone

from ob_projects.api.access import assert_internal, is_system_manager
from ob_projects.api.cards import users_info
from ob_projects.api.settings import can_manage
from ob_projects.api.week_plans import week_start

GITHUB = "https://github.com"
API = "https://api.github.com"
HISTORY_DAYS = 30
TREND_WEEKS = 12
COMMIT_LIMIT = 300
TASK_ID = re.compile(r"\bTASK-\d{4}-\d{3,6}\b", re.IGNORECASE)
APP_PATH = "/ob-projects"
# Read the code, open and close issues for tasks, see pull requests and releases.
PERMISSIONS = {"contents": "read", "metadata": "read", "issues": "write", "pull_requests": "read"}
EVENTS = ["push", "issues", "issue_comment", "pull_request", "release"]


# ---------------------------------------------------------------- connecting


@frappe.whitelist()
def get_github_status():
	_assert_system_manager()
	settings = frappe.get_single("OB GitHub Settings")
	return {
		"organization": settings.organization,
		"app_slug": settings.app_slug,
		"app_url": settings.app_url,
		"created": bool(settings.app_id),
		"installed": bool(settings.installation_id),
		"install_url": settings.app_url and f"{settings.app_url}/installations/new",
		"connected_by": users_info([settings.connected_by]).get(settings.connected_by),
		"connected_on": settings.connected_on,
		"last_delivery_on": settings.last_delivery_on,
		"webhook_url": _webhook_url(),
		"missing_permissions": _missing_permissions(settings),
		"permissions_url": settings.app_slug
		and f"{GITHUB}/organizations/{settings.organization}/settings/apps/{settings.app_slug}/permissions",
		"wanted_permissions": PERMISSIONS,
		"wanted_events": EVENTS,
	}


def _missing_permissions(settings):
	"""What an app made before a feature came in still lacks, as GitHub sees it now:
	permission names, then `event:<name>` for events it is not subscribed to."""
	if not settings.installation_id:
		return []
	try:
		installation = _app_get(f"/app/installations/{settings.installation_id}")
	except Exception:
		return []
	granted = installation.get("permissions") or {}
	rank = {"read": 1, "write": 2}
	missing = sorted(name for name, level in PERMISSIONS.items() if rank.get(granted.get(name), 0) < rank[level])
	subscribed = set(installation.get("events") or [])
	return missing + [f"event:{name}" for name in EVENTS if name not in subscribed]


@frappe.whitelist()
def start_connection(organization):
	"""What the browser posts to GitHub to create this site's app."""
	_assert_system_manager()
	organization = (organization or "").strip()
	if not re.fullmatch(r"[A-Za-z0-9-]+", organization):
		frappe.throw(_("Enter the GitHub organisation's name, as in github.com/<name>."))
	state = frappe.generate_hash(length=24)
	frappe.cache.set_value(
		f"ob_github_state:{state}", {"user": frappe.session.user, "organization": organization}, expires_in_sec=1800
	)
	host = frappe.utils.get_host_name()
	manifest = {
		# App names are unique across GitHub, so the site's own host is in it.
		"name": f"OB Projects ({host})"[:34],
		"url": get_url(APP_PATH),
		"hook_attributes": {"url": _webhook_url(), "active": True},
		"redirect_url": get_url("/api/method/ob_projects.api.github.manifest_callback"),
		"setup_url": get_url("/api/method/ob_projects.api.github.installation_callback"),
		"setup_on_update": True,
		"public": False,
		"default_permissions": PERMISSIONS,
		"default_events": EVENTS,
	}
	return {
		"action": f"{GITHUB}/organizations/{organization}/settings/apps/new?state={state}",
		"manifest": json.dumps(manifest),
	}


@frappe.whitelist(methods=["GET"])
def manifest_callback(code=None, state=None):
	"""GitHub sends the browser back here once the app exists; its keys are fetched once."""
	_assert_system_manager()
	started = frappe.cache.get_value(f"ob_github_state:{state}") if state else None
	if not started or started["user"] != frappe.session.user or not code:
		frappe.throw(_("This GitHub connection was not started here, or has expired. Start it again from Settings."))
	frappe.cache.delete_value(f"ob_github_state:{state}")

	response = requests.post(f"{API}/app-manifests/{code}/conversions", headers=_headers(), timeout=20)
	if not response.ok:
		frappe.throw(_("GitHub did not hand over the app: {0}").format(response.text[:200]))
	app = response.json()

	settings = frappe.get_single("OB GitHub Settings")
	settings.update(
		{
			"organization": started["organization"],
			"app_id": str(app["id"]),
			"app_slug": app["slug"],
			"app_url": app["html_url"],
			"client_id": app.get("client_id"),
			"client_secret": app.get("client_secret"),
			"webhook_secret": app["webhook_secret"],
			"private_key": app["pem"],
			"installation_id": None,
			"connected_by": frappe.session.user,
			"connected_on": now_datetime(),
		}
	)
	settings.save(ignore_permissions=True)
	# Kept even if the redirect that follows is never completed.
	_commit()
	# Straight on to installing it, which is the approval on the organisation.
	_redirect(f"{app['html_url']}/installations/new")


@frappe.whitelist(methods=["GET"])
def installation_callback(installation_id=None, setup_action=None):
	_assert_system_manager()
	if installation_id:
		frappe.db.set_single_value("OB GitHub Settings", "installation_id", str(installation_id))
		_commit()
		frappe.enqueue("ob_projects.api.github.sync_all_linked", queue="long", enqueue_after_commit=True)
	_redirect(get_url(f"{APP_PATH}/settings?section=github"))


@frappe.whitelist()
def disconnect():
	"""Forget the app here. The app itself stays on GitHub until deleted there."""
	_assert_system_manager()
	settings = frappe.get_single("OB GitHub Settings")
	for field in ("organization", "app_id", "app_slug", "app_url", "client_id", "installation_id", "connected_by", "connected_on"):
		settings.set(field, None)
	for field in ("client_secret", "webhook_secret", "private_key"):
		settings.set(field, None)
	settings.save(ignore_permissions=True)
	return get_github_status()


# ---------------------------------------------------------------- receiving


@frappe.whitelist(allow_guest=True, methods=["POST"])
def webhook():
	"""Every delivery is signed with the app's secret; anything unsigned is refused."""
	body = frappe.request.get_data() or b""
	secret = _secret("webhook_secret")
	signature = frappe.get_request_header("X-Hub-Signature-256") or ""
	expected = "sha256=" + hmac.new((secret or "").encode(), body, hashlib.sha256).hexdigest()
	if not secret or not hmac.compare_digest(signature, expected):
		frappe.throw(_("Invalid signature"), frappe.AuthenticationError)

	event = frappe.get_request_header("X-GitHub-Event")
	payload = json.loads(body or b"{}")
	if event == "push":
		record_push(payload)
	elif event in ("issues", "issue_comment", "pull_request", "release"):
		from ob_projects.api import github_issues

		{
			"issues": github_issues.record_issue_event,
			"issue_comment": github_issues.record_issue_comment,
			"pull_request": github_issues.record_pull_request,
			"release": github_issues.record_release,
		}[event](payload)
	elif event == "installation":
		action = payload.get("action")
		if action == "created":
			frappe.db.set_single_value("OB GitHub Settings", "installation_id", str(payload["installation"]["id"]))
		elif action == "deleted":
			frappe.db.set_single_value("OB GitHub Settings", "installation_id", None)
	frappe.db.set_single_value("OB GitHub Settings", "last_delivery_on", now_datetime())
	return {"ok": True}


def record_push(payload):
	repository = payload["repository"]["full_name"]
	ref = payload.get("ref") or ""
	if not ref.startswith("refs/heads/"):
		# A tag push carries no new work.
		return
	branch = ref.removeprefix("refs/heads/")
	pushed_at = now_datetime()
	pusher = (payload.get("pusher") or {}).get("name")
	for commit in payload.get("commits") or []:
		author = commit.get("author") or {}
		_save_commit(
			sha=commit["id"],
			repository=repository,
			branch=branch,
			message=commit.get("message"),
			url=commit.get("url"),
			committed_at=commit.get("timestamp"),
			author_name=author.get("name"),
			author_email=author.get("email"),
			github_login=author.get("username"),
			pushed_at=pushed_at,
			pushed_by=pusher,
		)


def _save_commit(**commit):
	if frappe.db.exists("OB Git Commit", commit["sha"]):
		# History synced first, then pushed: the push is what was missing.
		if commit.get("pushed_at"):
			frappe.db.set_value(
				"OB Git Commit",
				commit["sha"],
				{"pushed_at": commit["pushed_at"], "pushed_by": commit["pushed_by"], "branch": commit["branch"]},
				update_modified=False,
			)
		return
	commit["committed_at"] = _naive(commit.get("committed_at"))
	commit["user"] = _person(commit.get("github_login"), commit.get("author_email"))
	commit["task"] = _task_in(commit.get("message"), commit["repository"]) or _task_on_branch(
		commit.get("branch"), commit["repository"]
	)
	frappe.get_doc({"doctype": "OB Git Commit", **commit}).insert(ignore_permissions=True)


def _person(login, email):
	if login:
		user = frappe.db.get_value("Employee", {"github_username": login}, "user_id")
		if user:
			return user
	if email:
		return frappe.db.get_value("Employee", {"user_id": email}, "user_id") or frappe.db.get_value(
			"Employee", {"company_email": email}, "user_id"
		)
	return None


def _task_in(message, repository=None):
	"""The task ID in the message, or else the task whose issue it names (`#12`)."""
	from ob_projects.api.github_issues import task_for_issue_ref

	for found in TASK_ID.findall(message or ""):
		name = frappe.db.get_value("Task", {"name": found.upper()}, "name")
		if name:
			return name
	return task_for_issue_ref(repository, message) if repository else None


def _task_on_branch(branch, repository):
	"""A branch named for the work: `TASK-2026-00123-totals`, or GitHub's own
	`42-round-totals` / `issue-42` for the task's issue."""
	from ob_projects.api.github_issues import task_for_issue_ref

	if not branch:
		return None
	found = _task_in(branch)
	if found:
		return found
	number = re.match(r"(?:issue[-_/]?)?(\d+)(?:[-_/]|$)", branch, re.IGNORECASE)
	return task_for_issue_ref(repository, f"#{number.group(1)}") if number else None


# ---------------------------------------------------------------- history


def sync_all_linked():
	sync_repositories(_linked_repositories())


@frappe.whitelist()
def sync_now():
	_assert_system_manager()
	frappe.enqueue("ob_projects.api.github.sync_all_linked", queue="long")


def sync_repositories(repositories):
	"""The last month of each repository's default branch, for what no push delivered."""
	if not repositories or not frappe.db.get_single_value("OB GitHub Settings", "installation_id"):
		return
	since = f"{add_days(today(), -HISTORY_DAYS)}T00:00:00Z"
	for repository in repositories:
		try:
			for item in _paged(f"/repos/{repository}/commits", {"since": since}):
				commit = item["commit"]
				_save_commit(
					sha=item["sha"],
					repository=repository,
					branch=None,
					message=commit.get("message"),
					url=item.get("html_url"),
					committed_at=(commit.get("author") or {}).get("date"),
					author_name=(commit.get("author") or {}).get("name"),
					author_email=(commit.get("author") or {}).get("email"),
					github_login=(item.get("author") or {}).get("login"),
					pushed_at=None,
					pushed_by=None,
				)
			# A long sync keeps each repository's history once it is in.
			_commit()
		except Exception:
			frappe.log_error(title=f"GitHub history sync failed: {repository}")


@frappe.whitelist()
def list_repositories():
	"""What the installed app can see, to pick a project's repositories from."""
	assert_internal()
	if not frappe.db.get_single_value("OB GitHub Settings", "installation_id"):
		return []
	repositories = []
	for page in range(1, 11):
		response = _get("/installation/repositories", {"per_page": 100, "page": page})
		repositories += [row["full_name"] for row in response["repositories"]]
		if len(response["repositories"]) < 100:
			break
	return sorted(repositories, key=str.lower)


# ---------------------------------------------------------------- a project's code


@frappe.whitelist()
def get_project_code(project):
	from ob_projects.api.project_overview import _readable_project

	project = _readable_project(project).name
	repositories = project_repositories(project)
	since = add_days(today(), -7 * (TREND_WEEKS - 1) - 6)
	commits = (
		frappe.get_all(
			"OB Git Commit",
			filters={"repository": ["in", repositories], "committed_at": [">=", since]},
			fields=[
				"sha",
				"repository",
				"branch",
				"message",
				"url",
				"committed_at",
				"author_name",
				"github_login",
				"user",
				"task",
				"pushed_at",
				"pushed_by",
			],
			order_by="committed_at desc",
		)
		if repositories
		else []
	)
	people = users_info({row.user for row in commits if row.user})
	subjects = dict(
		frappe.get_all(
			"Task", filters={"name": ["in", [row.task for row in commits if row.task] or [""]]}, fields=["name", "subject"], as_list=True
		)
	)
	recent_cutoff = get_datetime(add_days(today(), -HISTORY_DAYS))
	for row in commits:
		row.person = people.get(row.user)
		row.task_subject = subjects.get(row.task)
		row.title = (row.message or "").split("\n", 1)[0]
	pushes = [row.pushed_at for row in commits if row.pushed_at]
	return {
		"connected": bool(frappe.db.get_single_value("OB GitHub Settings", "installation_id")),
		"repositories": repositories,
		"can_edit": can_manage(),
		"commits": [row for row in commits if get_datetime(row.committed_at) >= recent_cutoff][:COMMIT_LIMIT],
		"weeks": _weekly(commits),
		"last_push": max(pushes) if pushes else None,
		"people": _authors(commits),
	}


@frappe.whitelist()
def save_project_repositories(project, repositories):
	from ob_projects.api.project_overview import _readable_project

	_readable_project(project)
	if not can_manage():
		frappe.throw(_("Only Projects Managers link repositories."), frappe.PermissionError)
	repositories = frappe.parse_json(repositories) if isinstance(repositories, str) else repositories
	cleaned = []
	for repository in repositories or []:
		repository = repository.strip().removeprefix(f"{GITHUB}/").strip("/")
		if not re.fullmatch(r"[\w.-]+/[\w.-]+", repository):
			frappe.throw(_("{0} is not a repository. Use owner/name.").format(repository))
		if repository.lower() not in {row.lower() for row in cleaned}:
			cleaned.append(repository)
	doc = frappe.get_doc("Project", project)
	doc.set("ob_repositories", [{"repository": repository} for repository in cleaned])
	doc.save()
	added = [row for row in cleaned if not frappe.db.exists("OB Git Commit", {"repository": row})]
	if added:
		frappe.enqueue("ob_projects.api.github.sync_repositories", repositories=added, queue="long", enqueue_after_commit=True)
	return get_project_code(project)


@frappe.whitelist()
def sync_project(project):
	from ob_projects.api.project_overview import _readable_project

	_readable_project(project)
	frappe.enqueue(
		"ob_projects.api.github.sync_repositories", repositories=project_repositories(project), queue="long"
	)


def project_repositories(project):
	return frappe.get_all(
		"OB Project Repository",
		filters={"parent": project, "parenttype": "Project", "parentfield": "ob_repositories"},
		pluck="repository",
		order_by="idx asc",
	)


def task_commits(task):
	return frappe.get_all(
		"OB Git Commit",
		filters={"task": task},
		fields=["sha", "repository", "branch", "message", "url", "committed_at", "author_name", "user", "released_in"],
		order_by="committed_at desc",
		limit=50,
	)


def _weekly(commits):
	first = week_start(add_days(today(), -7 * (TREND_WEEKS - 1)))
	weeks = {add_days(first, 7 * index): 0 for index in range(TREND_WEEKS)}
	for row in commits:
		start = week_start(getdate(row.committed_at))
		if start in weeks:
			weeks[start] += 1
	return [{"week": str(start), "commits": count} for start, count in weeks.items()]


def _authors(commits):
	counts = {}
	for row in commits:
		key = row.user or row.github_login or row.author_name
		entry = counts.setdefault(
			key,
			{"user": row.user, "person": row.person, "name": (row.person or {}).get("full_name") or row.github_login or row.author_name, "commits": 0},
		)
		entry["commits"] += 1
	return sorted(counts.values(), key=lambda row: -row["commits"])


def _linked_repositories():
	return sorted(
		set(
			frappe.get_all(
				"OB Project Repository", filters={"parenttype": "Project", "parentfield": "ob_repositories"}, pluck="repository"
			)
		)
	)


# ---------------------------------------------------------------- people


@frappe.whitelist()
def get_github_people():
	"""Who is who on GitHub: each active employee's username, and the logins seen
	in commits that match nobody, with how much each has committed."""
	_assert_system_manager()
	since = add_days(today(), -HISTORY_DAYS)
	counts = {
		login: (commits, last)
		for login, commits, last in frappe.db.sql(
			"""select github_login, count(*), max(committed_at) from `tabOB Git Commit`
			where ifnull(github_login, '') != '' and committed_at >= %s group by github_login""",
			since,
		)
	}
	employees = frappe.get_all(
		"Employee",
		filters={"status": "Active", "user_id": ["is", "set"]},
		fields=["name", "employee_name", "user_id", "github_username", "designation"],
		order_by="employee_name asc",
	)
	matched = set()
	people = []
	info = users_info([row.user_id for row in employees])
	for row in employees:
		login = (row.github_username or "").strip()
		key = next((name for name in counts if name.lower() == login.lower()), None) if login else None
		if key:
			matched.add(key)
		people.append(
			{
				"employee": row.name,
				"user": row.user_id,
				"person": info.get(row.user_id),
				"full_name": row.employee_name,
				"designation": row.designation,
				"github_username": login or None,
				"commits": counts[key][0] if key else 0,
				"last_commit": counts[key][1] if key else None,
			}
		)
	# Committers matched by email instead of username are known too.
	by_email = set(
		frappe.get_all(
			"OB Git Commit", filters={"user": ["is", "set"], "committed_at": [">=", since]}, pluck="github_login", distinct=True
		)
	)
	unmatched = [
		{"login": login, "commits": commits, "last_commit": last}
		for login, (commits, last) in counts.items()
		if login not in matched and login not in by_email
	]
	return {
		"people": people,
		"unmatched": sorted(unmatched, key=lambda row: -row["commits"]),
		"days": HISTORY_DAYS,
	}


@frappe.whitelist(methods=["POST"])
def save_github_username(employee, github_username=None):
	"""Set someone's GitHub username, and claim the commits it already made."""
	_assert_system_manager()
	login = (github_username or "").strip().removeprefix("@").removeprefix(f"{GITHUB}/").strip("/") or None
	if login and not re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})", login):
		frappe.throw(_("{0} is not a GitHub username.").format(login))
	if login:
		taken = frappe.db.get_value(
			"Employee", {"github_username": login, "name": ["!=", employee]}, "employee_name"
		)
		if taken:
			frappe.throw(_("{0} is already {1}'s GitHub username.").format(login, taken))
	frappe.db.set_value("Employee", employee, "github_username", login)
	user = frappe.db.get_value("Employee", employee, "user_id")
	if login and user:
		frappe.db.sql(
			"update `tabOB Git Commit` set user = %s where github_login = %s and ifnull(user, '') = ''",
			(user, login),
		)
	return get_github_people()


# ---------------------------------------------------------------- talking to GitHub


def is_connected():
	return bool(frappe.db.get_single_value("OB GitHub Settings", "installation_id"))


def api(method, path, payload=None):
	"""One call as the installed app. GET takes `payload` as its query string."""
	response = requests.request(
		method,
		f"{API}{path}",
		params=payload if method == "GET" else None,
		json=payload if method != "GET" else None,
		headers={**_headers(), "Authorization": f"Bearer {_token()}"},
		timeout=30,
	)
	if not response.ok:
		frappe.throw(_("GitHub refused {0} {1}: {2}").format(method, path, response.text[:300]))
	return response.json() if response.content else {}


@frappe.whitelist()
def project_repository_options(project):
	"""The repositories a task on this project can be for."""
	assert_internal()
	if not project or not frappe.has_permission("Project", "read", project):
		return []
	return project_repositories(project)


def _app_get(path):
	"""A call as the app itself rather than its installation."""
	response = requests.get(f"{API}{path}", headers={**_headers(), "Authorization": f"Bearer {_app_jwt()}"}, timeout=20)
	response.raise_for_status()
	return response.json()


def _token():
	"""An installation token, good for an hour; kept for fifty minutes.

	Kept per installation: after a reconnect, the old app's token would still be
	served for the rest of its fifty minutes, without the new app's permissions."""
	settings = frappe.get_single("OB GitHub Settings")
	key = f"ob_github_token:{settings.installation_id}"
	cached = frappe.cache.get_value(key)
	if cached:
		return cached
	response = requests.post(
		f"{API}/app/installations/{settings.installation_id}/access_tokens",
		headers={**_headers(), "Authorization": f"Bearer {_app_jwt()}"},
		timeout=20,
	)
	response.raise_for_status()
	token = response.json()["token"]
	frappe.cache.set_value(key, token, expires_in_sec=50 * 60)
	return token


def _app_jwt():
	import jwt

	now = int(time.time())
	app_id = frappe.db.get_single_value("OB GitHub Settings", "app_id")
	return jwt.encode({"iat": now - 60, "exp": now + 540, "iss": app_id}, _secret("private_key"), algorithm="RS256")


def _get(path, params=None):
	response = requests.get(
		f"{API}{path}", params=params, headers={**_headers(), "Authorization": f"Bearer {_token()}"}, timeout=30
	)
	response.raise_for_status()
	return response.json()


def _paged(path, params, pages=10):
	for page in range(1, pages + 1):
		rows = _get(path, {**params, "per_page": 100, "page": page})
		yield from rows
		if len(rows) < 100:
			return


def _headers():
	return {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}


def _secret(field):
	from frappe.utils.password import get_decrypted_password

	return get_decrypted_password("OB GitHub Settings", "OB GitHub Settings", field, raise_exception=False)


def _webhook_url():
	return get_url("/api/method/ob_projects.api.github.webhook")


def _naive(value):
	"""GitHub's ISO times carry a zone; they are stored in the site's own time."""
	if not value:
		return None
	moment = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
	if moment.tzinfo:
		moment = convert_utc_to_system_timezone(moment.astimezone(timezone.utc).replace(tzinfo=None))
	return moment.replace(tzinfo=None)


def _commit():
	# Tests run inside one transaction that is rolled back afterwards.
	if not frappe.flags.in_test:
		frappe.db.commit()


def _redirect(location):
	frappe.local.response["type"] = "redirect"
	frappe.local.response["location"] = location


def _assert_system_manager():
	assert_internal()
	if not is_system_manager():
		frappe.throw(_("Only a System Manager connects GitHub."), frappe.PermissionError)
