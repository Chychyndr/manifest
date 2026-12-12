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

## Branch lifecycle

Delete a task branch after its PR is confirmed merged into `main` (or the designated default integration branch). Do not delete a branch solely because its PR is closed, checks passed, or a merge was requested. For squash and rebase merges, use GitHub's merged PR status rather than commit ancestry alone.

Keep open and draft PR branches, closed but unmerged PR branches, the default branch, protected or long-lived branches, and branches referenced by another open PR (as head or base). If the branch has received additional commits since the merge, preserve it unless those commits are independently verified as integrated. Do not delete forks or someone else's work without permission. If eligibility is uncertain, leave the branch in place and report why.

For repositories where disposable task branches are used only for PRs into the default branch and are never shared by multiple PRs, enable GitHub's native **Settings → General → Pull Requests → Automatically delete head branches** with owner approval. It applies to merged PRs regardless of their base branch; do not enable it for repositories whose non-default-target merges or shared branches require retention. In those repositories, verify the conditions above and use the merged PR's Delete branch action when eligible. Verify cleanup after merge. Do not add a recurring CI job or force-delete local branches for routine cleanup.

With owner approval and admin access, the native setting can be enabled from a local checkout using `gh repo edit --delete-branch-on-merge`. See [GitHub documentation](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/configuring-pull-request-merges/managing-the-automatic-deletion-of-branches). This policy does not authorize merging a PR.

## Commit messages

Follow the project's existing convention. Where none exists, use a short Conventional Commits subject (`type(scope): imperative summary`); explain non-obvious intent, migrations or breaking changes in the body and link the relevant issue. Preserve required attribution and never invent contributors. Optional original: caveman-commit.
