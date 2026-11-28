#!/usr/bin/env bash
# Run from a clean consumer checkout after the reviewed manifest is installed.
set -euo pipefail
source_dir="$(cd "$(dirname "$0")/.." && pwd)"
python3 "$source_dir/scripts/manifest.py" stage-update .
if git diff --cached --quiet; then echo "Already installed"; exit 0; fi

branch="chore/manifest-$VERSION"
git switch -c "$branch"
git config user.name "github-actions[bot]"
git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
git commit -m "Update manifest to $VERSION"
gh auth setup-git

# A retry may encounter a branch left by a previous failed PR creation.
# Reuse only an identical candidate tree; never overwrite a divergent branch.
if git ls-remote --exit-code --heads origin "refs/heads/$branch" >/dev/null; then
  git fetch --no-tags origin "refs/heads/$branch"
  if [ "$(git rev-parse 'FETCH_HEAD^{tree}')" != "$(git rev-parse 'HEAD^{tree}')" ]; then
    echo "Existing update branch differs; review it manually before retrying." >&2
    exit 1
  fi
else
  status=$?
  if [ "$status" -ne 2 ]; then exit "$status"; fi
  git push origin "$branch"
fi

existing=$(gh pr list --repo "$GITHUB_REPOSITORY" --head "$branch" --base "$BASE" --state open --json number --jq '.[0].number // empty')
if [ -n "$existing" ]; then echo "Update PR #$existing already exists"; exit 0; fi

title="Update manifest to $VERSION"
gh label create chore --repo "$GITHUB_REPOSITORY" --color ededed || gh label list --repo "$GITHUB_REPOSITORY" --search chore
gh label create area:manifest --repo "$GITHUB_REPOSITORY" --color 0e8a16 || gh label list --repo "$GITHUB_REPOSITORY" --search area:manifest
issue=$(gh issue list --repo "$GITHUB_REPOSITORY" --state open --search "$title in:title" --json number,title --jq "map(select(.title == \"$title\"))[0].number // empty")
if [ -z "$issue" ]; then
  url=$(gh issue create --repo "$GITHUB_REPOSITORY" --title "$title" --label chore --label area:manifest --body "Review manifest $VERSION at $COMMIT; run project checks and verify rollback.")
  issue=${url##*/}
fi
gh pr create --repo "$GITHUB_REPOSITORY" --base "$BASE" --head "$branch" --title "$title" --draft --label chore --label area:manifest --body "Closes #$issue. Installed reviewed commit $COMMIT and checked manifest integrity. Run full project checks and update reusable workflow SHA references before review. Roll back by reverting this PR."
