# Jira PR Status Agent

Polls Azure DevOps every N minutes and updates Jira ticket statuses based on PR activity.

## How it works

1. Every poll, the agent fetches all **active** PRs and recently **completed** PRs.
2. It extracts Jira ticket keys from the PR title and source branch name (pattern: `[A-Z]+-\d+`, e.g. `PROJ-123`).
3. It applies the correct Jira transition based on the PR's **target branch** and **event**:

| Target branch | PR event | Jira status |
|---|---|---|
| `dev`, `develop`, `feature/*` | Opened | In Development |
| `prep`, `pre-prod`, `release/*` | Opened | In Review |
| `stag`, `staging` | Opened | In Staging |
| `main`, `master`, `prod` | Opened | Ready for Release |
| any | Merged | Advance one step in progression |
| any | Declined / abandoned | Revert one step back |

Status progression: `In Development → In Review → In Staging → Ready for Release → Done`

---

## Prerequisites

- Python 3.9+
- Azure DevOps **Personal Access Token** with `Code (read)` scope
- Jira **API token** (generate at https://id.atlassian.com/manage-profile/security/api-tokens)

---

## Setup

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

### 2. Configure credentials

Either edit `config.py` directly, or export environment variables (recommended):

```bash
export ADO_ORG="your-azure-org"
export ADO_PROJECT="your-project"
export ADO_PAT="your-ado-pat"

export JIRA_BASE_URL="https://your-org.atlassian.net"
export JIRA_EMAIL="you@your-org.com"
export JIRA_API_TOKEN="your-jira-api-token"

export POLL_INTERVAL_MINUTES="5"
```

### 3. Match your Jira status names exactly

Open your Jira board, go to **Board settings → Columns** and note the exact status names. Update `config.py` (or env vars) if they differ:

```bash
export STATUS_DEV="In Development"
export STATUS_PREP="In Review"
export STATUS_STAG="In Staging"
export STATUS_PROD="Ready for Release"
export STATUS_DONE="Done"
```

### 4. Run

```bash
python agent.py
```

---

## Docker deployment

```bash
# Build
docker build -t jira-pr-agent .

# Run
docker run -d \
  -e ADO_ORG="your-org" \
  -e ADO_PROJECT="your-project" \
  -e ADO_PAT="your-pat" \
  -e JIRA_BASE_URL="https://your-org.atlassian.net" \
  -e JIRA_EMAIL="you@your-org.com" \
  -e JIRA_API_TOKEN="your-token" \
  -e POLL_INTERVAL_MINUTES="5" \
  --name jira-pr-agent \
  --restart unless-stopped \
  jira-pr-agent
```

---

## PR title / branch naming convention

Your PRs must include the Jira ticket key somewhere in the **title** or **source branch name**:

```
# PR title examples
PROJ-123 Add user authentication
feat: PROJ-456 - fix login redirect

# Branch name examples
feature/PROJ-123-user-auth
PROJ-456/fix-login
```

---

## Notes

- The agent uses an **in-memory seen-tracker** to avoid processing the same PR event twice within a session. If restarted, it will re-evaluate all PRs — Jira's idempotent transitions mean this is safe (transitioning to the current status is a no-op if already there).
- For production use with many repositories, consider persisting the seen-tracker to a file or Redis.
- To add more environments, extend the `ENV_RULES` list in `agent.py` and add the status to `STATUS_PROGRESSION`.
