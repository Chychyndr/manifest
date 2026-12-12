# Manifest development contract

Read rules/workflow.md and rules/context.md once. Select other rules and skills by task: quality for code/UI, security for sensitive changes, documentation for prose, releases and CI for publication. Apply concise communication and editorial passes; use ub-mode and ponytail for code changes and review. For UI work, use impeccable and anti-ai-design; apply modern-web-guidance when changing web code. Use grill-me for requested plan stress-tests, self-learning for reusable verified procedures, and agents-best-practices for agent runtime architecture. Read only relevant skills in skills/ once. Follow the repository's approved scope and safety constraints first.

Keep this repository stack-neutral. Use Python 3.11+ standard library for the installer and tests. Use uv for Python environments. Never include private project content, unpublished credentials or unlicensed upstream material. Do not automatically execute third-party code.

Run python -m unittest discover -s tests -v and python scripts/manifest.py validate before marking a PR ready. Use one Issue and separate branch; no self-merge. Report actual checks and blockers.

Keep CHANGELOG.md current for substantive changes. Prepare releases in a PR, publish only after explicit owner approval and successful checks.
