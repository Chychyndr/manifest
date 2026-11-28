# Manifest development contract

Read rules/workflow.md, rules/quality.md, rules/security.md, rules/documentation.md and rules/ci.md and rules/releases.md before work. Apply the appropriate skills in skills/; their descriptions are automatic triggers. Always use caveman and humanizer; use ub-mode and ponytail for code changes and review. Read other relevant skills only once. Follow the repository's approved scope and safety constraints first.

Keep this repository stack-neutral. Use Python 3.11+ standard library for the installer and tests. Use uv for Python environments. Never include private project content, unpublished credentials or unlicensed upstream material. Do not automatically execute third-party code.

Run python -m unittest discover -s tests -v and python scripts/manifest.py validate before marking a PR ready. Use one Issue and separate branch; no self-merge. Report actual checks and blockers.

Keep CHANGELOG.md current for substantive changes. Prepare releases in a PR, publish only after explicit owner approval and successful checks.
