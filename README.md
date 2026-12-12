# Manifest

Shared development standards, agent skills, composable profiles and quality checks for projects of any size.

## Install

Use a reviewed checkout of this repository (pin a full commit for repeatable installs). Python 3.11+ is required; the installer has no external dependencies.

```sh
git clone https://github.com/Chychyndr/manifest.git
cd manifest
git checkout <reviewed-commit>
uv run --no-project --python 3.12 python scripts/manifest.py install ../my-project --profile python --profile backend --dry-run
uv run --no-project --python 3.12 python scripts/manifest.py install ../my-project --profile python --profile backend
```

The installer creates .manifest/ and namespaced .agents/skills/manifest-* files, and creates a root AGENTS.md only if missing. Root instructions remain project-owned and editable after creation. Existing project instructions are preserved: add a link to .manifest/AGENTS.md yourself if necessary. Templates are staged under .manifest/templates/; copy and adapt deliberately. No dependencies, hooks, remote changes or project workflows are enabled automatically.

Re-run install from a reviewed newer checkout with the desired profiles to update. A dry run reports the plan; local changes to managed files or collisions stop installation. Keep .manifest/state.json tracked with managed files. Hashes normalize CRLF/LF for Windows and Linux checkouts; they detect drift, not malicious edits to both files and state. Never copy secrets into it. The installer includes the manifest license at .manifest/LICENSE and exact upstream license/notice files at .manifest/licenses/upstream/. The project root LICENSE stays untouched.

## Portable agents and low-context tools

AGENTS.md is the single project entrypoint. Codex, Cursor, OpenCode, Amp, Cline, Roo Code, Kilo Code, Windsurf, Qwen Code, Junie and other compatible agents can read it directly. Add --agent all (or select claude, gemini, copilot, amazon-q individually) to generate lightweight native entrypoints. Other clients can read AGENTS.md manually. See [agent support](rules/agents.md) and [context budget](rules/context.md). No agent-specific runtime, API key or tool dependency is required.

```sh
python scripts/manifest.py detect ../my-project
python scripts/manifest.py install ../my-project --detect --agent all --dry-run
python scripts/manifest.py install ../my-project --detect --agent all
python scripts/manifest.py upstream impeccable --init
python scripts/manifest.py install ../my-project --original impeccable
python ../my-project/.manifest/scripts/manifest.py doctor ../my-project
python ../my-project/.manifest/scripts/manifest.py context ../my-project --task ui --stats
````

Use a matching --release/--commit pair on every pinned install/update. Detection proposes profiles from bounded project markers; manual profiles remain authoritative (ambiguous domains such as research require explicit selection; Telegram bots can be suggested from known dependency markers). Install and update output is compact; use --dry-run --verbose to review every changed path. Context --stats reports selected file sizes, not model token counts. Doctor is read-only and offline; pass --latest vX.Y.Z for an explicit version comparison. Use run --verbose to stream full logs; normal runs summarize successes and retain bounded failure output plus a local log. Optional original skills are copied only after explicit selection and verification. Existing selections persist unless explicitly changed. See [upstream skills](rules/upstream-skills.md). Copy and adapt the optional Dependabot template only for ecosystems in use.

## Releases and updates

See [release rules](rules/releases.md) and [consumer update instructions](rules/consumer-updates.md). For a pinned installation use `--release vX.Y.Z --commit FULL_SHA` from the matching clean Git checkout. An omitted profile list preserves existing profiles; `--core-only` explicitly removes them. Opt-in templates support weekly update notices and manually approved draft update PRs.

Prepare releases by recording changes in CHANGELOG.md, then `python scripts/release.py prepare vX.Y.Z` and commit the prepared changelog in a reviewed PR. After merge, run **Publish release** in Actions on the default branch with the prepared tag and exact commit SHA. It verifies the release commit, runs tests, and publishes only on successful checks. Configure required reviewers for the `release` environment if desired. Never move tags; use a corrective release. No release is created by a normal push. For existing consumers, manually adopt the updated workflow template after reviewing it; the installer does not overwrite active workflows.

## Branch cleanup

Follow the [branch lifecycle policy](rules/workflow.md#branch-lifecycle): remove task branches only after a confirmed merge into the integration branch and preserve unmerged work. Enable native GitHub branch cleanup only when the repository workflow fits the policy and the owner approves. No extra CI job is needed.

## Checks

```sh
python .manifest/scripts/manifest.py check .
python .manifest/scripts/manifest.py run .
```

Copy .manifest/templates/project-checks.json to .manifest/project-checks.json and configure the actual project commands as argv arrays. The run command requires this explicit configuration; it executes trusted local commands without a shell. Profile JSON lists suggestions only. Install tool dependencies in the project using its own package manager. CI callers can copy the workflow template and replace MANIFEST_COMMIT with a reviewed full SHA; the reusable workflow checks integrity by default. Add stack-specific CI for dependencies, services, browser tests and deployment.

## Profiles

- **python** — uv, Ruff, pytest, Pyright
- **static-web** — Browser, Playwright, axe-core, Lighthouse
- **frontend** — ESLint, Prettier, Vitest, Playwright, axe-core, Lighthouse
- **backend** — Stack-specific unit and integration tests
- **telegram-bot** — Mocked transport, integration tests
- **desktop** — dotnet test or stack-specific tests
- **android** — Gradle, JUnit
- **go** — go test, go vet, gofmt
- **research** — Schema validation, fixture tests, provenance audits
- **docker** — Docker Compose, Trivy

Combine profiles freely; do not install tools irrelevant to the project.

## Skills

- **manifest-ub-mode** — Before modifying code, tests, or fixing a defect.
- **manifest-ponytail** — When implementing or reviewing code.
- **manifest-caveman** — Every task, when communicating with the owner.
- **manifest-humanizer** — Every authored or edited human-readable text, including UI, docs, issues, PRs, comments and commit messages.
- **manifest-deslopify** — When reviewing documentation or public-facing long-form prose.
- **manifest-impeccable** — Substantial UI design, animation, redesign or visual audit.
- **manifest-anti-ai-design** — UI design, implementation and visual review; remove generic visual patterns and unnecessary elements.
- **manifest-modern-web-guidance** — When changing web code, browser APIs or frontend behavior.
- **manifest-junior-to-senior** — Architecture decisions, difficult implementations or code review.
- **manifest-last-20-percent** — Before declaring a substantial change complete.
- **manifest-context-canary** — Long tasks, handoffs or context compression.
- **manifest-loop-factory** — Iterative visual, performance or quality work with measurable acceptance criteria.
- **manifest-security-review** — Auth, secrets, networking, deployment, dependencies, storage, permissions or sensitive data changes.
- **manifest-parallel-work** — Two or more independent changes when delegation is available.
- **manifest-grill-me** — Requested plan stress-test or decision interview.
- **manifest-self-learning** — Capture reusable, verified project procedures.
- **manifest-agents-best-practices** — AI agent runtime architecture, tools, memory and orchestration.

These concise, independently authored local playbooks are not official upstream skills with similar names. See skills.lock for inventory and provenance. Fifteen original upstream skills are available through ten optional, pinned Git submodules. See [upstream skills](rules/upstream-skills.md) for selective initialization and licenses. Never execute hooks automatically.

## Contributing

See AGENTS.md and rules/. Validate locally with:

```sh
python scripts/manifest.py validate
python -m unittest discover -s tests -v
```

MIT license for original content. External projects named in recommendations retain their respective licenses.
