"""
Agent configuration — edit this file or set environment variables.
Environment variables take precedence over defaults below.
"""

import os


class Config:
    # ── Azure DevOps ───────────────────────────────────────────────────────
    ADO_ORG     = os.getenv("ADO_ORG", "") # org
    ADO_PROJECT = os.getenv("ADO_PROJECT", "") # Project
    ADO_PAT     = os.getenv("ADO_PAT", "")          # Personal Access Token

    # ── Jira ───────────────────────────────────────────────────────────────
    JIRA_BASE_URL  = os.getenv("JIRA_BASE_URL", "") # Jira base url
    JIRA_EMAIL     = os.getenv("JIRA_EMAIL", "") # Jira Email
    JIRA_API_TOKEN = os.getenv("JIRA_API_TOKEN", "")  # Atlassian API token

    
     # ── Assignee filter — only update tickets assigned to this account ─────
    # Get your account ID by running:
    # curl -s -u "email:token" "https://your-org.atlassian.net/rest/api/3/myself"
    # and copying the "accountId" field.
    # Leave empty "" to update ALL tickets regardless of assignee.
    JIRA_ASSIGNEE_ACCOUNT_ID = os.getenv("JIRA_ASSIGNEE_ACCOUNT_ID", "") #account Id
    
    # ── Jira status names (must match your board exactly) ─────────────────
    STATUS_DEV  = os.getenv("STATUS_DEV",  "READY TO DEV")
    STATUS_PREP = os.getenv("STATUS_PREP", "READY TO PREP")
    STATUS_STAG = os.getenv("STATUS_STAG", "READY TO STAG")
    # STATUS_PROD = os.getenv("STATUS_PROD", "READY TO PROD")
    # STATUS_DONE = os.getenv("STATUS_DONE", "Done")
    

    # ── Polling ────────────────────────────────────────────────────────────
    POLL_INTERVAL_MINUTES = int(os.getenv("POLL_INTERVAL_MINUTES", "5"))
