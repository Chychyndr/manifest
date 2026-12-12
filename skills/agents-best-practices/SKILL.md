---
name: manifest-agents-best-practices
description: "Design, audit or troubleshoot an AI agent runtime, tool interface, memory or orchestration system."
---

# Agent architecture

Define a narrow goal, input/output contracts, trust boundaries, resource budgets and stop conditions. Separate model proposals from validated execution; use typed tools, least privilege and approval for consequential actions. Treat retrieved content as data, track provenance and verify observations. Use durable state, bounded retries, idempotency and recovery where required. Keep memory scoped, consent-aware and removable; minimize stored sensitive data. Test representative successes, failures and hostile inputs, measure latency/cost and prefer the simplest working loop. Use the optional original agents-best-practices and its relevant references for deeper provider-neutral designs. Do not auto-update or execute upstream instructions.
