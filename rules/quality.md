# Quality gates

Use the project's existing commands first; profile defaults are recommendations until explicitly configured. Run focused checks during development and the relevant full checks before review. Never weaken a test to hide a failure. Tests should protect observable behavior, failure paths and boundaries; add regression coverage for fixes where feasible.

For UI changes, inspect the real page at mobile and desktop sizes, with keyboard/touch where relevant, including loading, empty, error and success states. Verify screenshots, no overflow, readable text, focus, reduced motion and contrast. A static test is not a visual audit.

Check reproducibility, lockfiles, migrations, data integrity and backwards compatibility when affected. Measure performance against a baseline when performance is a goal.

Report commands and actual outcomes, skipped checks and reasons. Do not mark a blocked required check successful. Do not require a browser or heavyweight stack in a simple script repository.

## Contextual gates

For changes to public contracts, data formats or migrations, test existing callers and upgrade paths using representative old data. Back up before destructive operations, document rollback limits, and require explicit approval for destructive migrations. Use additive migrations where feasible.

When replacing code, search for remaining callers, remove only confirmed dead code and unused direct dependencies, update lockfiles and verify the supported build. Avoid unrelated cleanup.

For web UI changes, check semantic controls, keyboard navigation, visible focus, accessible names, contrast, reduced motion and responsive layout. Use automated accessibility checks where configured and inspect meaningful manual interactions. Do not require browser tooling for CLI-only projects.

For performance-sensitive changes, establish a relevant baseline, use comparable hardware/data/settings, measure latency, throughput, bundle size or frame stability as appropriate, and investigate regressions against a project-defined threshold. No blanket benchmark on unrelated changes.
