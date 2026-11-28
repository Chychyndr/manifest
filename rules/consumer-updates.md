# Consumer update and rollback

Install from a reviewed clean release checkout. A release tag and full SHA must match the checkout; the state records both. Omitting profiles during updates preserves the previous selection. Downgrading requires an explicit flag, and a moved tag is rejected. Older unpinned installations remain supported and can adopt a release pin.

On Windows PowerShell or any shell with Git and Python:

1. In the manifest checkout, fetch tags and checkout the reviewed tag: git fetch --tags; git checkout --detach v1.0.0. Use the actual released version; v1.0.0 is an example, not a published release.
2. In the consumer repo, create a new branch and run the manifest installer from that checkout with --release v1.0.0 --commit FULL_SHA --dry-run, then again without --dry-run.
3. Review the diff, update any reusable workflow references to the same reviewed SHA, run integrity and full project checks, then commit and open a linked PR.
4. Roll back by reverting that PR, including any changed workflow pins. Alternatively repeat installation from an approved previous tag and SHA with --allow-downgrade. Local modifications still block overwrites. Run checks again.

Opt-in automation: copy manifest-update-notice.yml from .manifest/templates/workflows/ into .github/workflows/ for a weekly notice when a newer stable release exists; it creates at most one issue per release. Copy manifest-update.yml for an explicit workflow_dispatch that installs a reviewed version and opens a draft PR. Enable Actions to create PRs only if the owner approves; GitHub token-triggered checks may require approval or a separate run. Existing branches, permissions or label policy can block automated PR creation; use the local procedure instead. Review and repin reusable workflow references manually before marking the draft ready. Neither workflow merges or deploys. Keep notification and update workflows disabled unless wanted.
