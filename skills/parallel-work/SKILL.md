---
name: manifest-parallel-work
description: "Two or more independent changes when delegation is available."
---

# parallel-work

Separate work by Issue and worktree. Assign non-overlapping files, inputs and acceptance criteria. One coordinator owns shared contracts, lockfiles and migrations. Integrate in dependency order, inspect diffs and run integration tests; otherwise work sequentially.

When delegating, provide the exact scope, allowed files and evidence expected. Ask investigators for file:line and symbol references, implementers for changed paths and verification, and reviewers for actionable findings with severity and location. Avoid duplicate scans and broad delegation for small tasks. Never assume a provider-specific subagent exists. Optional original: cavecrew.
