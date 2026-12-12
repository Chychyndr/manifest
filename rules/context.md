# Context and token budget

- Read the root AGENTS.md and the shared index once per task. Load the applicable rules and skills by task, not the entire repository, and reread only changed or forgotten instructions.
- Prefer compact local playbooks; use an original only when its extra guidance is needed. Do not read both for the same purpose. Communication and editorial passes are concise and already summarized in the index; open their detailed skills only if needed.
- Inspect relevant files, symbols, diffs and focused search results. Avoid whole-tree scans, repeated reads, long successful logs, and unrelated documentation.
- Run focused checks during work and the applicable full suite before review/release. Reuse evidence only for the same relevant files, dependencies, configuration and environment; never reuse stale results for required gates. Summarize outcomes; inspect failure logs only as needed. Keep full logs local and redact secrets before sharing.
- Split independent work only when delegation saves time or context, not by default. Share concise handoffs with scope, commit, decisions, open risks and test evidence. Do not duplicate the same investigation across agents.
- Never omit necessary security, correctness, accessibility or migration checks to save tokens. Use context --stats to measure the selected instruction files in bytes without an LLM call; bytes are not tokens. Measure actual token use with the chosen client on representative tasks; no fixed savings are promised.

For explicit instruction compression, preserve meaning, code blocks, commands, links, paths, identifiers, numbers and constraints. Review the diff, retain a recoverable original and verify important instructions before replacing a file. Never send sensitive text to another provider without explicit approval; do not run external compression scripts automatically. Optional original: caveman-compress.
