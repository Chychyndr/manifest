# Development workflow

- Read project instructions, current default branch, related issues and PRs. Determine scope and acceptance criteria before editing.
- One independently reviewable task per Issue and branch; link the PR to its issue with Closes #N when complete. Multiple PRs for a large issue are allowed only when their dependencies are explicit; close it on the final PR.
- Assign exactly one type label (bug, feature, enhancement, documentation, chore) and at least one existing area label. Keep labels in sync. Use real GitHub labels; report missing permissions.
- Use separate worktrees for independent tasks where available; avoid concurrent edits to shared contracts, migrations and lockfiles. Integrate and test together.
- Never merge, deploy, force-push, rewrite shared history or change repository settings without explicit owner approval.
- Keep changes small and cohesive. No scope creep, speculative abstractions, dependency churn, or unrequested feature changes.
- Open a draft PR while work is ongoing. Mark ready for review only when criteria and required checks are satisfied; list blockers honestly.
- Review the actual diff and test results for the submitted commit. Keep PRs concise: change, reason, evidence, limitations.

- Record substantive changes in CHANGELOG.md and plan a release after major changes; follow [release rules](releases.md).
