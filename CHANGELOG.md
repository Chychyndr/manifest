# Changelog

## [Unreleased]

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
