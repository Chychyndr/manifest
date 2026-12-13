# Changelog

## [Unreleased]

## [v1.2.0] - 2026-12-13

### Added
- Anti-AI Design playbook for UI tasks, with automatic installation and task-specific context selection.
- Compact plan stress-testing, verified workflow learning and agent architecture playbooks, with task-specific context selection.
- Nine additional opt-in upstream originals, shared repository pins, exact license notices and root-level references for agent architecture.

### Changed
- Refine UI detail, delegation handoffs, review findings, commit messages and safe instruction compression. Update the Caveman original to its current reviewed pin.

### Fixed
- Initialize the pinned originals explicitly before release verification, and exercise the same checks in relevant pull requests.

### Upgrade
- Existing profile, adapter and original selections are preserved. Review the new local playbooks and optional originals before updating consumers. Revert the consumer update PR to roll back.

## [v1.1.0] - 2026-11-29

### Added
- Portable agent entrypoints, task-specific context selection, profile detection and offline diagnostics.
- Opt-in verified original skills with preserved references and licenses.
- Concise test output, conditional quality checks and optional dependency update configuration.
- Release-only cross-platform validation and upstream pin checks.

### Changed
- Keep ordinary PR checks on one Linux runner, with optional native adapters and original skills disabled by default. Summarize install plans and test output; provide full paths and logs on request.

### Fixed
- Detect missing required files even when their inventory entries are removed. Report malformed state and invalid or empty check configurations without a traceback. Require web evidence before suggesting a frontend profile for Node.js projects.

### Upgrade
- Previous selections remain unchanged unless explicitly updated. Existing consumers may adopt the new update/release workflow templates after review; rollback across v1.1.0 is safest by reverting the update PR.

## [v1.0.2] - 2026-11-29

### Changed
- Define safe cleanup of task branches after confirmed merges into the default integration branch. Preserve open, unmerged, protected, shared, and subsequently modified branches.

### Fixed
- Restore the published v1.0.1 changelog and prepare the correct release notes.

## [v1.0.1] - 2026-11-29

### Fixed
- Resume an interrupted update PR when the existing remote branch has the same content; preserve divergent branches and avoid duplicate open PRs.
- Stage only managed paths, excluding Python bytecode and unmanaged consumer files.
- Install the manifest MIT license and exact pinned upstream license and notice files; preserve the consumer's own license.

### Upgrade
- Existing consumers must review and replace the copied update workflow template once to enable retry-safe updates. No active workflow is overwritten by the installer.

## [v1.0.0] - 2026-11-29

### Added
- Shared agent skills, ten stack profiles, development and quality rules.
- Safe installer, update validation and reusable CI.
- Pinned optional upstream skills.
- SemVer release preparation and owner-approved publication, release rules for consumer projects.
- Verified release pins, downgrade protection, update notices and isolated consumer smoke tests.

### Compatibility
- Existing unpinned installations can adopt a reviewed release while preserving selected profiles and local instructions. Use the update procedure in rules/consumer-updates.md.
- Revert the consumer update PR to roll back. Release publication and deployment remain separate, owner-approved operations.
