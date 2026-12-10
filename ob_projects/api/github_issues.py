"""A task of a coding kind becomes a GitHub issue, and the issue drives the task.

A task whose type is Development work (`Task Type.ob_role`, the same role the
Contribution report credits), on a project with a linked repository, opens an issue in
the project's first repository the moment it is created. The developer — or the
coding agent they hand the issue to — works from the issue: its body carries the
task's description and checklist, and asks for `#<number>` or the task ID in
commit messages, which is how commits find their way back to the task.

From then on the two move together:

- closing the issue as done sends the task for review (or finishes it, on work
  with no review);
- closing or cancelling the task closes the issue, and deleting it closes the
  issue as not planned;
- a send-back reopens the issue with the reason, so whoever picks it up again
  reads what was wrong where they work;
- who is on the task is who is assigned on GitHub, through each person's GitHub
  username on their Employee record.

Pull requests that name the issue and releases that ship its commits are
recorded, so a task can say when work started, when it was done and when it
reached the client. Every call to GitHub runs in the background after the
change is saved: GitHub being slow or down never stops anyone's work here.
"""

import re
from urllib.parse import quote

import frappe
from frappe import _
from frappe.utils import get_url, md_to_html, now_datetime, to_markdown
from frappe.utils.html_utils import sanitize_html

from ob_projects.api.github import _commit, _naive, _person, api, is_connected, project_repositories

CLOSED = "Closed"
# What a task says about itself on GitHub, as labels a developer can filter by.
LABEL_FIELDS = (("task_type", "type"), ("ob_work_nature", "nature"), ("priority", "priority"), ("task_size", "size"), ("ob_module", "module"))
LABEL_COLOURS = {"type": "1d76db", "nature": "fbca04", "priority": "d93f0b", "size": "0e8a16", "module": "5319e7"}
# A change to any of these is a change to the issue's title, body or labels.
ISSUE_FIELDS = ("subject", "description", "exp_end_date") + tuple(field for field, _prefix in LABEL_FIELDS)
ISSUE_REF = re.compile(r"(?<![\w/])#(\d+)\b")
# The send-back moves: whatever was waiting on someone else goes back to the builder.
WAITING = {"Submitted for Review", "Owner Review", "UAT Queued", "Client Review"}


# ---------------------------------------------------------------- from tasks


def validate_task(doc, method=None):
	"""Every task has a project; development work on a project with several
	repositories says which one it is for, since that is where its issue opens."""
	if doc.is_new() and not doc.project:
		frappe.throw(_("Pick the project this task belongs to."))
	repositories = project_repositories(doc.project) if doc.project else []
	if doc.get("ob_repository"):
		if doc.ob_repository not in repositories:
			frappe.throw(
				_("{0} is not one of this project's repositories: {1}.").format(
					doc.ob_repository, ", ".join(repositories) or _("it has none")
				)
			)
		issue = frappe.db.get_value("OB GitHub Issue", {"task": doc.name}, "repository") if not doc.is_new() else None
		if issue and issue != doc.ob_repository:
			frappe.throw(_("This task's GitHub issue is already in {0}.").format(issue))
		return
	if len(repositories) == 1:
		doc.ob_repository = repositories[0]
	elif repositories and is_development(doc) and (
		doc.is_new() or doc.has_value_changed("task_type") or doc.has_value_changed("project")
	):
		frappe.throw(
			_("This project has {0} repositories. Pick the one this work goes in: {1}.").format(
				len(repositories), ", ".join(repositories)
			),
			title=_("Which repository?"),
		)


def is_development(task):
	# Untyped work is not assumed to be code: a call or a list would open an issue.
	return bool(task.task_type) and frappe.db.get_value("Task Type", task.task_type, "ob_role") == "Development"


def issue_repository(task):
	"""Where the task's issue opens: its own repository, or its project's only one."""
	if task.get("ob_repository"):
		return task.ob_repository
	repositories = project_repositories(task.project) if task.project else []
	return repositories[0] if len(repositories) == 1 else None


def on_task_change(doc, method=None):
	"""Task hooks: open, close or reopen the issue as the task moves."""
	if frappe.flags.in_import or frappe.flags.in_install:
		return
	issue = frappe.db.get_value("OB GitHub Issue", {"task": doc.name}, ["name", "state"], as_dict=True)
	if not issue:
		if wants_issue(doc):
			_later("create_issue", task=doc.name)
		return

	before = doc.get_doc_before_save()
	moved = before and before.cycle_status != doc.cycle_status
	if issue.state == "Open" and (doc.cycle_status == CLOSED or doc.status == "Cancelled"):
		_later("set_issue_state", issue=issue.name, state="closed", reason="not_planned" if doc.status == "Cancelled" else "completed")
	elif moved and doc.cycle_status == "In Progress" and before.cycle_status in WAITING and doc.last_rejection_reason:
		_later("reopen_with_reason", issue=issue.name, reason=doc.last_rejection_reason, by=frappe.session.user)
	if before and any(before.get(field) != doc.get(field) for field in ISSUE_FIELDS):
		_later("sync_issue", issue=issue.name)


def on_task_trash(doc, method=None):
	issue = frappe.db.get_value("OB GitHub Issue", {"task": doc.name}, ["name", "repository", "number", "state"], as_dict=True)
	if not issue:
		return
	if issue.state == "Open":
		_later("close_deleted", repository=issue.repository, number=issue.number)
	frappe.delete_doc("OB GitHub Issue", issue.name, ignore_permissions=True)


def on_assignment_change(doc, method=None):
	"""ToDo hook: who is on the task is who is assigned on GitHub."""
	if doc.reference_type != "Task" or not doc.reference_name:
		return
	issue = frappe.db.get_value("OB GitHub Issue", {"task": doc.reference_name}, "name")
	if issue:
		_later("sync_assignees", issue=issue)


def wants_issue(task):
	"""Coding work on a project with a repository, on a connected site."""
	if task.get("ob_review_for") or task.get("parent_task") or not task.project or not task.task_type:
		# Review tasks and parts of a split task are not separate pieces of code.
		return False
	if task.status == "Cancelled" or task.cycle_status == CLOSED:
		return False
	return is_development(task) and bool(issue_repository(task)) and is_connected()


@frappe.whitelist(methods=["POST"])
def open_issue(task_name):
	"""Open the issue by hand, for a task whose type does not open one by itself."""
	from ob_projects.api.access import assert_can_read_task

	assert_can_read_task(task_name)
	if not frappe.has_permission("Task", "write", task_name):
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	task = frappe.get_doc("Task", task_name)
	if not task.project or not project_repositories(task.project):
		frappe.throw(_("Link a repository to this task's project first, on its Code tab."))
	if not issue_repository(task):
		frappe.throw(_("Pick the task's repository first."))
	if not is_connected():
		frappe.throw(_("GitHub is not connected. A System Manager connects it in Settings."))
	return create_issue(task_name)


# ---------------------------------------------------------------- talking to GitHub (in the background)


def create_issue(task):
	if frappe.db.exists("OB GitHub Issue", {"task": task}):
		return issue_for_task(task)
	doc = frappe.get_doc("Task", task)
	repository = issue_repository(doc)
	labels = ensure_labels(repository, task_labels(doc))
	created = api("POST", f"/repos/{repository}/issues", {"title": doc.subject, "body": issue_body(doc), "labels": labels})
	frappe.get_doc(
		{
			"doctype": "OB GitHub Issue",
			"task": doc.name,
			"repository": repository,
			"number": created["number"],
			"url": created["html_url"],
			"title": created["title"],
			"state": "Open",
			"opened_on": _naive(created.get("created_at")) or now_datetime(),
		}
	).insert(ignore_permissions=True)
	_note(doc.name, _("Opened GitHub issue {0}").format(_link(repository, created["number"], created["html_url"])))
	_commit()
	sync_assignees(frappe.db.get_value("OB GitHub Issue", {"task": doc.name}, "name"))
	return issue_for_task(doc.name)


def sync_assignees(issue):
	row = frappe.get_doc("OB GitHub Issue", issue)
	wanted = set(github_logins(_open_assignees(row.task)))
	current = {person["login"] for person in api("GET", _path(row)).get("assignees") or []}
	path = f"{_path(row)}/assignees"
	if current - wanted:
		api("DELETE", path, {"assignees": sorted(current - wanted)})
	if wanted - current:
		# GitHub quietly leaves out anyone who cannot be assigned in the repository.
		api("POST", path, {"assignees": sorted(wanted - current)})


def sync_issue(issue):
	"""The task changed: its issue's title, body and our labels follow."""
	row = frappe.get_doc("OB GitHub Issue", issue)
	task = frappe.get_doc("Task", row.task)
	api("PATCH", _path(row), {"title": task.subject, "body": issue_body(task)})
	wanted = set(ensure_labels(row.repository, task_labels(task)))
	current = {label["name"] for label in api("GET", f"{_path(row)}/labels")}
	ours = {name for name in current if _is_our_label(name)}
	for name in ours - wanted:
		api("DELETE", f"{_path(row)}/labels/{quote(name, safe='')}")
	if wanted - current:
		api("POST", f"{_path(row)}/labels", {"labels": sorted(wanted - current)})
	frappe.db.set_value("OB GitHub Issue", row.name, "title", task.subject, update_modified=False)


def task_labels(task):
	"""`type: Bug`, `nature: Integration`, `priority: High`, `size: M`, `module: Integrations`."""
	return [f"{prefix}: {task.get(field)}" for field, prefix in LABEL_FIELDS if task.get(field)]


def ensure_labels(repository, names):
	"""Make the labels the repository lacks; GitHub refuses an issue naming one it has not got."""
	if not names:
		return []
	key = f"ob_github_labels:{repository}"
	known = set(frappe.cache.get_value(key) or [])
	missing = [name for name in names if name not in known]
	if missing:
		known = {label["name"] for label in api("GET", f"/repos/{repository}/labels", {"per_page": 100})}
		for name in names:
			if name not in known:
				prefix = name.split(":", 1)[0]
				api("POST", f"/repos/{repository}/labels", {"name": name, "color": LABEL_COLOURS.get(prefix, "ededed")})
				known.add(name)
		frappe.cache.set_value(key, sorted(known), expires_in_sec=24 * 3600)
	return names


def _is_our_label(name):
	return any(name.startswith(f"{prefix}: ") for _field, prefix in LABEL_FIELDS)


def set_issue_state(issue, state, reason="completed"):
	row = frappe.get_doc("OB GitHub Issue", issue)
	api("PATCH", _path(row), {"state": state, "state_reason": reason})
	_record_state(row, state, reason, by=None)


def reopen_with_reason(issue, reason, by=None):
	row = frappe.get_doc("OB GitHub Issue", issue)
	who = frappe.utils.get_fullname(by) if by else _("The reviewer")
	api("POST", f"{_path(row)}/comments", {"body": f"**Sent back by {who}:**\n\n{to_markdown(reason) or reason}"})
	if row.state == "Closed":
		api("PATCH", _path(row), {"state": "open"})
		_record_state(row, "open", "reopened", by=None)


def close_deleted(repository, number):
	api("PATCH", f"/repos/{repository}/issues/{number}", {"state": "closed", "state_reason": "not_planned"})


# ---------------------------------------------------------------- from GitHub (webhook)


def record_issue_event(payload):
	action = payload.get("action")
	data = payload.get("issue") or {}
	row = _issue_row(payload["repository"]["full_name"], data.get("number"))
	if not row:
		return
	# A pull request linked from the issue's sidebar sends nothing of its own; it is
	# read whenever the issue changes.
	refresh_links(row.name)
	if action not in ("closed", "reopened"):
		return
	reason = data.get("state_reason") or ("completed" if action == "closed" else "reopened")
	login = (payload.get("sender") or {}).get("login")
	if not _record_state(row, "closed" if action == "closed" else "open", reason, by=login, at=data.get("closed_at")):
		# Already known: the change was made from here.
		return
	if action == "closed" and reason == "completed":
		_finish_task(row, login)
	else:
		verb = _("closed as not planned") if action == "closed" else _("reopened")
		_note(row.task, _("GitHub issue {0} was {1} by {2}.").format(_link(row.repository, row.number, row.url), verb, login or "GitHub"))


def record_pull_request(payload):
	action = payload.get("action")
	pull = payload.get("pull_request") or {}
	if action not in ("opened", "closed", "reopened", "edited"):
		return
	repository = payload["repository"]["full_name"]
	branch = (pull.get("head") or {}).get("ref")
	rows = _issues_named(repository, " ".join(filter(None, [pull.get("title"), pull.get("body"), branch])))
	rows += _branch_issues(repository, branch) + _closing_issues(repository, pull.get("number"))
	seen = set()
	for row in rows:
		if row.name in seen:
			continue
		seen.add(row.name)
		changes = {}
		if not row.pull_request_url:
			changes.update(pull_request_url=pull.get("html_url"), pull_request_opened_on=_naive(pull.get("created_at")))
		if action == "closed" and pull.get("merged") and not row.merged_on:
			changes.update(pull_request_url=pull.get("html_url"), merged_on=_naive(pull.get("merged_at")))
			_note(row.task, _("Pull request {0} merged.").format(f'<a href="{pull.get("html_url")}">#{pull.get("number")}</a>'))
		if changes:
			frappe.db.set_value("OB GitHub Issue", row.name, changes, update_modified=False)


def record_issue_comment(payload):
	"""A comment on the issue shows in the task's activity, under its author if we know them."""
	if payload.get("action") != "created":
		return
	comment = payload.get("comment") or {}
	author = comment.get("user") or {}
	# Our own app's comments came from the task in the first place.
	if comment.get("performed_via_github_app") or author.get("type") == "Bot":
		return
	row = _issue_row(payload["repository"]["full_name"], (payload.get("issue") or {}).get("number"))
	if not row:
		return
	login = author.get("login")
	user = _person(login, None)
	body = md_to_html(comment.get("body") or "") or ""
	link = f'<a href="{comment.get("html_url")}">{_("on GitHub")}</a>'
	content = f"{body}<p class='text-ink-gray-5'>— {login} {link}</p>"
	doc = frappe.get_doc(
		{
			"doctype": "Comment",
			"comment_type": "Comment",
			"reference_doctype": "Task",
			"reference_name": row.task,
			"content": sanitize_html(content),
			"comment_email": user or login,
			"comment_by": frappe.utils.get_fullname(user) if user else login,
		}
	)
	doc.insert(ignore_permissions=True)
	refresh_links(row.name)


def share_comment(task, content):
	"""A comment written on the task goes to its issue, so the developer reads it where they work."""
	issue = frappe.db.get_value("OB GitHub Issue", {"task": task}, "name")
	if issue:
		_later("post_comment", issue=issue, content=content, by=frappe.session.user)


def post_comment(issue, content, by=None):
	row = frappe.get_doc("OB GitHub Issue", issue)
	who = frappe.utils.get_fullname(by) if by else _("Someone")
	api("POST", f"{_path(row)}/comments", {"body": f"**{who}** (on the task):\n\n{to_markdown(content) or content}"})


@frappe.whitelist(methods=["POST"])
def refresh_issue(task_name):
	"""Read the issue's linked pull requests again, from the task drawer."""
	from ob_projects.api.access import assert_can_read_task

	assert_can_read_task(task_name)
	issue = frappe.db.get_value("OB GitHub Issue", {"task": task_name}, "name")
	if issue:
		refresh_links(issue)
	return issue_for_task(task_name)


def refresh_links(issue):
	"""The pull requests GitHub counts as closing the issue — linked by text or from its sidebar."""
	row = frappe.get_doc("OB GitHub Issue", issue)
	owner, name = row.repository.split("/", 1)
	try:
		data = _graphql(
			"""query($owner: String!, $name: String!, $number: Int!) {
				repository(owner: $owner, name: $name) { issue(number: $number) {
					closedByPullRequestsReferences(first: 5, includeClosedPrs: true) {
						nodes { number url createdAt mergedAt } } } } }""",
			{"owner": owner, "name": name, "number": row.number},
		)
	except Exception:
		frappe.log_error(title=f"GitHub issue: reading pull requests of {row.repository}#{row.number} failed")
		return
	pulls = (((data.get("repository") or {}).get("issue") or {}).get("closedByPullRequestsReferences") or {}).get("nodes") or []
	if not pulls:
		return
	merged = [pull for pull in pulls if pull.get("mergedAt")]
	pull = merged[0] if merged else pulls[0]
	changes = {"pull_request_url": pull["url"], "pull_request_opened_on": _naive(pull.get("createdAt"))}
	if pull.get("mergedAt"):
		changes["merged_on"] = _naive(pull["mergedAt"])
		if not row.merged_on:
			_note(row.task, _("Pull request {0} merged.").format(f'<a href="{pull["url"]}">#{pull["number"]}</a>'))
	frappe.db.set_value("OB GitHub Issue", row.name, changes, update_modified=False)


def record_release(payload):
	"""Each commit is stamped with the first release that shipped it."""
	if payload.get("action") not in ("published", "released"):
		return
	release = payload.get("release") or {}
	if release.get("draft") or release.get("prerelease"):
		return
	repository = payload["repository"]["full_name"]
	tag, released_on = release.get("tag_name"), _naive(release.get("published_at")) or now_datetime()
	previous = _previous_tag(repository, tag)
	if previous:
		shas = [row["sha"] for row in api("GET", f"/repos/{repository}/compare/{previous}...{tag}").get("commits") or []]
		filters = {"name": ["in", shas or [""]]}
	else:
		# The first release ships everything before it.
		filters = {"repository": repository, "committed_at": ["<=", released_on]}
	filters["released_in"] = ["is", "not set"]
	for sha in frappe.get_all("OB Git Commit", filters=filters, pluck="name"):
		frappe.db.set_value("OB Git Commit", sha, {"released_in": tag, "released_on": released_on}, update_modified=False)


def task_for_issue_ref(repository, message):
	"""The task a commit means when it says `#12` instead of the task's ID."""
	for number in ISSUE_REF.findall(message or ""):
		task = frappe.db.get_value("OB GitHub Issue", {"repository": repository, "number": int(number)}, "task")
		if task:
			return task
	return None


# ---------------------------------------------------------------- reading


def issue_for_task(task):
	"""The issue, pull request, release and timings, for the task drawer."""
	row = frappe.db.get_value(
		"OB GitHub Issue",
		{"task": task},
		["repository", "number", "url", "state", "state_reason", "opened_on", "closed_on", "closed_by", "pull_request_url", "merged_on"],
		as_dict=True,
	)
	commits = frappe.get_all(
		"OB Git Commit",
		filters={"task": task},
		fields=["committed_at", "released_in", "released_on"],
		order_by="committed_at asc",
	)
	released = [row for row in commits if row.released_in]
	# Shipped once everything on it has shipped: the latest release that carried any of it.
	shipped = max(released, key=lambda commit: commit.released_on) if released and len(released) == len(commits) else None
	if not row and not commits:
		return None
	timeline = {
		"opened_on": row.opened_on if row else None,
		"first_commit_on": commits[0].committed_at if commits else None,
		"merged_on": row.merged_on if row else None,
		"closed_on": row.closed_on if row else None,
		"released_on": shipped.released_on if shipped else None,
		"released_in": shipped.released_in if shipped else None,
	}
	return {"issue": row, "timeline": timeline}


def can_open_issue(task):
	return (
		not frappe.db.exists("OB GitHub Issue", {"task": task.name})
		and bool(task.project)
		and not task.get("ob_review_for")
		and bool(project_repositories(task.project))
		and is_connected()
	)


def github_logins(users):
	if not users:
		return []
	return [
		login.strip()
		for login in frappe.get_all(
			"Employee", filters={"user_id": ["in", users], "github_username": ["is", "set"]}, pluck="github_username"
		)
		if login and login.strip()
	]


# ---------------------------------------------------------------- helpers


def issue_body(task):
	lines = []
	description = to_markdown(task.description or "").strip()
	if description:
		lines += [description, ""]
	checklist = [row.label for row in task.get("checklist_items") or [] if row.label]
	if checklist:
		lines += ["### Done when", *[f"- [ ] {label}" for label in checklist], ""]
	details = [f"**Task:** [{task.name}]({get_url(f'/ob-projects/?task={task.name}')})"]
	project_name = frappe.db.get_value("Project", task.project, "project_name")
	details.append(f"**Project:** {project_name or task.project}")
	if task.task_type:
		details.append(f"**Type:** {task.task_type}")
	if task.task_size:
		details.append(f"**Size:** {task.task_size}")
	if task.exp_end_date:
		details.append(f"**Due:** {task.exp_end_date}")
	lines += [
		"---",
		" · ".join(details),
		"",
		f"Put `{task.name}` or this issue's number (`#123`) in commit messages so the work shows on the task. "
		"A branch made with GitHub's *Create a branch* on this issue links by itself. "
		"Close this issue when the work is done: the task goes for review.",
	]
	return "\n".join(lines)


def _finish_task(row, login):
	"""The issue is done, so the task moves on as if its builder had pressed the button."""
	from ob_projects.api.lifecycle import _is_short, apply_transition

	task = frappe.get_doc("Task", row.task)
	user = _person(login, None)
	original = frappe.session.user
	frappe.set_user(user or "Administrator")
	try:
		steps = []
		if task.cycle_status in ("Created", "Assigned"):
			steps.append("In Progress")
		if task.cycle_status in ("Created", "Assigned", "In Progress"):
			steps.append(CLOSED if _is_short(task) else "Submitted for Review")
		for status in steps:
			apply_transition(task, status, reason=_("GitHub issue #{0} closed").format(row.number), actor_role="Team Member")
			task.reload()
		where = _("sent for review") if "Submitted for Review" in steps else (_("closed") if steps else _("left as it was"))
		_note(row.task, _("GitHub issue {0} was closed by {1}; the task was {2}.").format(_link(row.repository, row.number, row.url), login or "GitHub", where))
	except frappe.ValidationError as error:
		_note(row.task, _("GitHub issue {0} was closed, but the task could not move on: {1}").format(_link(row.repository, row.number, row.url), error))
	finally:
		frappe.set_user(original)


def _record_state(row, state, reason, by=None, at=None):
	"""Write the issue's state here; False when it already said so."""
	state = "Closed" if state == "closed" else "Open"
	if row.state == state:
		return False
	frappe.db.set_value(
		"OB GitHub Issue",
		row.name,
		{
			"state": state,
			"state_reason": reason,
			"closed_on": (_naive(at) or now_datetime()) if state == "Closed" else None,
			"closed_by": by if state == "Closed" else None,
		},
		update_modified=False,
	)
	row.state = state
	return True


def _issue_row(repository, number):
	name = frappe.db.get_value("OB GitHub Issue", {"repository": repository, "number": number}, "name")
	return frappe.get_doc("OB GitHub Issue", name) if name else None


def _issues_named(repository, text):
	from ob_projects.api.github import TASK_ID

	rows, seen = [], set()
	for number in ISSUE_REF.findall(text or ""):
		row = _issue_row(repository, int(number))
		if row and row.name not in seen:
			rows.append(row)
			seen.add(row.name)
	for found in TASK_ID.findall(text or ""):
		name = frappe.db.get_value("OB GitHub Issue", {"task": found.upper()}, "name")
		if name and name not in seen:
			rows.append(frappe.get_doc("OB GitHub Issue", name))
			seen.add(name)
	return rows


def _branch_issues(repository, branch):
	"""GitHub's own branch for an issue is `16-short-title`."""
	match = re.match(r"(?:issue[-_/]?)?(\d+)(?:[-_/]|$)", branch or "", re.IGNORECASE)
	row = _issue_row(repository, int(match.group(1))) if match else None
	return [row] if row else []


def _closing_issues(repository, number):
	"""The issues a pull request is linked to, including from the issue's sidebar."""
	if not number:
		return []
	owner, name = repository.split("/", 1)
	try:
		data = _graphql(
			"""query($owner: String!, $name: String!, $number: Int!) {
				repository(owner: $owner, name: $name) { pullRequest(number: $number) {
					closingIssuesReferences(first: 10) { nodes { number repository { nameWithOwner } } } } } }""",
			{"owner": owner, "name": name, "number": number},
		)
	except Exception:
		frappe.log_error(title=f"GitHub issue: reading issues of pull request {repository}#{number} failed")
		return []
	nodes = (((data.get("repository") or {}).get("pullRequest") or {}).get("closingIssuesReferences") or {}).get("nodes") or []
	rows = [_issue_row(node["repository"]["nameWithOwner"], node["number"]) for node in nodes]
	return [row for row in rows if row]


def _graphql(query, variables):
	result = api("POST", "/graphql", {"query": query, "variables": variables})
	if result.get("errors"):
		frappe.throw(str(result["errors"])[:300])
	return result.get("data") or {}


def _previous_tag(repository, tag):
	releases = [row for row in api("GET", f"/repos/{repository}/releases", {"per_page": 30}) if not row.get("draft") and not row.get("prerelease")]
	tags = [row["tag_name"] for row in releases]
	if tag in tags and tags.index(tag) + 1 < len(tags):
		return tags[tags.index(tag) + 1]
	return None


def _open_assignees(task):
	return frappe.get_all(
		"ToDo", filters={"reference_type": "Task", "reference_name": task, "status": "Open"}, pluck="allocated_to"
	)


def _path(row):
	return f"/repos/{row.repository}/issues/{row.number}"


def _link(repository, number, url):
	return f'<a href="{url}">{repository.split("/")[-1]}#{number}</a>'


def _note(task, content):
	frappe.get_doc(
		{
			"doctype": "Comment",
			"comment_type": "Info",
			"reference_doctype": "Task",
			"reference_name": task,
			"content": content,
		}
	).insert(ignore_permissions=True)


BACKGROUND = {
	"create_issue": create_issue,
	"sync_issue": sync_issue,
	"post_comment": post_comment,
	"sync_assignees": sync_assignees,
	"set_issue_state": set_issue_state,
	"reopen_with_reason": reopen_with_reason,
	"close_deleted": close_deleted,
}


def _later(action, **kwargs):
	# `action`, not `method`: frappe.enqueue's own first argument is called method.
	# A task saved twice in one request asks twice; one issue is opened.
	key = ":".join(str(value) for value in kwargs.values())
	frappe.enqueue(
		"ob_projects.api.github_issues.run_logged",
		queue="short",
		enqueue_after_commit=True,
		job_id=f"ob_github:{action}:{key}",
		deduplicate=True,
		action=action,
		job_kwargs=kwargs,
	)


def run_logged(action, job_kwargs):
	"""One background call to GitHub; a failure is logged, never raised into someone's work."""
	try:
		BACKGROUND[action](**job_kwargs)
	except Exception:
		frappe.log_error(title=f"GitHub issue: {action} failed", message=frappe.get_traceback())
