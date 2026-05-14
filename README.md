# JIRA-PR-Agent
A lightweight Python automation agent that keeps Jira ticket statuses in sync with Azure DevOps pull request activity. Instead of manually updating Jira every time a PR is raised, the agent polls Azure DevOps every 5 minutes and automatically transitions the linked Jira ticket to the correct status based on which environment the PR targets.
