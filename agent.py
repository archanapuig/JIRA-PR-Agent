"""
Jira PR Status Agent
Azure DevOps → Jira status sync via scheduled polling
Triggers only on PR opened — no merge/decline logic.
"""

from __future__ import annotations

import re
import time
import logging
import schedule
import requests
from requests.auth import HTTPBasicAuth
from config import Config

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
log = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Branch → Jira status mapping
# ---------------------------------------------------------------------------

ENV_RULES = [
    (r"^(dev|develop|development)$",           "dev",  Config.STATUS_DEV),
    (r"^(prep|pre-prod|prerelease/|release/)", "prep", Config.STATUS_PREP),
    (r"^(stag|staging)$",                      "stag", Config.STATUS_STAG),
    # (r"^(main|master|prod|production)$",       "prod", Config.STATUS_PROD),
]


def resolve_env(target_branch: str):
    for pattern, env, status in ENV_RULES:
        if re.match(pattern, target_branch, re.IGNORECASE):
            return env, status
    return None, None


# ---------------------------------------------------------------------------
# Jira ticket key extraction
# ---------------------------------------------------------------------------

JIRA_KEY_RE = re.compile(r"\b([A-Z][A-Z0-9]+-\d+)\b")


def extract_ticket_keys(text: str):
    return list(dict.fromkeys(JIRA_KEY_RE.findall(text or "")))


# ---------------------------------------------------------------------------
# Azure DevOps client
# ---------------------------------------------------------------------------

class AzureDevOpsClient:
    BASE = "https://dev.azure.com/{org}/{project}/_apis"

    def __init__(self):
        self.session = requests.Session()
        self.session.auth = HTTPBasicAuth("", Config.ADO_PAT)
        self.session.headers.update({"Content-Type": "application/json"})
        self.base = self.BASE.format(org=Config.ADO_ORG, project=Config.ADO_PROJECT)

    def get_active_pull_requests(self):
        url = f"{self.base}/git/pullrequests"
        params = {
            "searchCriteria.status": "active",
            "api-version": "7.1",
            "$top": 200,
        }
        resp = self.session.get(url, params=params)
        resp.raise_for_status()
        return resp.json().get("value", [])


# ---------------------------------------------------------------------------
# Jira client
# ---------------------------------------------------------------------------

class JiraClient:
    def __init__(self):
        self.auth = HTTPBasicAuth(Config.JIRA_EMAIL, Config.JIRA_API_TOKEN)
        self.headers = {"Accept": "application/json", "Content-Type": "application/json"}
        self.base = Config.JIRA_BASE_URL.rstrip("/")

    def get_issue(self, key: str):
        url = f"{self.base}/rest/api/3/issue/{key}"
        resp = requests.get(url, auth=self.auth, headers=self.headers)
        if resp.status_code == 404:
            return None
        resp.raise_for_status()
        return resp.json()

    def get_transitions(self, key: str):
        url = f"{self.base}/rest/api/3/issue/{key}/transitions"
        resp = requests.get(url, auth=self.auth, headers=self.headers)
        resp.raise_for_status()
        return resp.json().get("transitions", [])

    def transition_issue(self, key: str, target_status: str) -> bool:
        transitions = self.get_transitions(key)
        match = next(
            (t for t in transitions if t["to"]["name"].lower() == target_status.lower()),
            None,
        )
        if not match:
            log.warning(
                "No transition to '%s' available for %s. Available: %s",
                target_status, key,
                [t["to"]["name"] for t in transitions],
            )
            return False

        url = f"{self.base}/rest/api/3/issue/{key}/transitions"
        payload = {"transition": {"id": match["id"]}}
        resp = requests.post(url, json=payload, auth=self.auth, headers=self.headers)
        if resp.status_code in (200, 204):
            log.info("✓ %s → '%s'", key, target_status)
            return True
        log.error("Failed to transition %s: %s %s", key, resp.status_code, resp.text)
        return False

    def get_current_status(self, key: str):
        issue = self.get_issue(key)
        if issue:
            return issue["fields"]["status"]["name"]
        return None


# ---------------------------------------------------------------------------
# State tracker — avoids re-processing the same PR
# ---------------------------------------------------------------------------

class SeenTracker:
    def __init__(self):
        self._seen = set()

    def mark(self, pr_id: int):
        self._seen.add(pr_id)

    def has_seen(self, pr_id: int) -> bool:
        return pr_id in self._seen


tracker = SeenTracker()


# ---------------------------------------------------------------------------
# Core agent logic
# ---------------------------------------------------------------------------

ado = AzureDevOpsClient()
jira = JiraClient()


def process_pr(pr: dict):
    pr_id = pr["pullRequestId"]
    title = pr.get("title", "")
    source_branch = pr.get("sourceRefName", "").replace("refs/heads/", "")
    target_branch = pr.get("targetRefName", "").replace("refs/heads/", "")

    if tracker.has_seen(pr_id):
        return

    keys = extract_ticket_keys(title) or extract_ticket_keys(source_branch)
    if not keys:
        log.debug("PR #%s: no Jira keys found — skipping", pr_id)
        tracker.mark(pr_id)
        return

    _, env_status = resolve_env(target_branch)
    if not env_status:
        log.debug("PR #%s: target branch '%s' not mapped — skipping", pr_id, target_branch)
        tracker.mark(pr_id)
        return

    for key in keys:
        issue = jira.get_issue(key)
        if not issue:
            log.warning("%s not found in Jira — skipping", key)
            continue

        assignee = issue.get("fields", {}).get("assignee") or {}
        assignee_id = assignee.get("accountId", "")
        assignee_name = assignee.get("displayName", "unassigned")

        if Config.JIRA_ASSIGNEE_ACCOUNT_ID and assignee_id != Config.JIRA_ASSIGNEE_ACCOUNT_ID:
            log.info("Skipping %s — assigned to %s, not you", key, assignee_name)
            continue

        log.info("PR #%s → %s  |  %s → '%s'", pr_id, target_branch, key, env_status)
        jira.transition_issue(key, env_status)

    tracker.mark(pr_id)


def poll():
    log.info("── Polling Azure DevOps ──────────────────────────")
    try:
        active_prs = ado.get_active_pull_requests()
        log.info("Found %d active PRs", len(active_prs))
        for pr in active_prs:
            process_pr(pr)
    except requests.HTTPError as exc:
        log.error("HTTP error during poll: %s", exc)
    except Exception as exc:
        log.exception("Unexpected error during poll: %s", exc)
    log.info("── Poll complete ─────────────────────────────────")


# ---------------------------------------------------------------------------
# Test helper
# ---------------------------------------------------------------------------

def test_single_branch(target_branch: str, ticket_key: str):
    fake_pr = {
        "pullRequestId": 99999,
        "title": f"{ticket_key} test PR",
        "sourceRefName": "refs/heads/feature/test",
        "targetRefName": f"refs/heads/{target_branch}",
        "status": "active",
        "mergeStatus": "queued",
    }

    log.info("── TEST MODE ─────────────────────────────────────")
    process_pr(fake_pr)
    log.info("── TEST DONE — revert ticket manually in Jira ────")


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import sys

    if len(sys.argv) > 1 and sys.argv[1] == "--test":
        ticket = sys.argv[2] if len(sys.argv) > 2 else "WLD-597"
        branch = sys.argv[3] if len(sys.argv) > 3 else "develop"
        test_single_branch(branch, ticket)
    else:
        log.info("Jira PR Agent starting — polling every %d minute(s)", Config.POLL_INTERVAL_MINUTES)
        poll()
        schedule.every(Config.POLL_INTERVAL_MINUTES).minutes.do(poll)
        while True:
            schedule.run_pending()
            time.sleep(10)