# Quality gates

Use the project's existing commands first; profile defaults are recommendations until explicitly configured. Run focused checks during development and the relevant full checks before review. Never weaken a test to hide a failure. Tests should protect observable behavior, failure paths and boundaries; add regression coverage for fixes where feasible.

For UI changes, inspect the real page at mobile and desktop sizes, with keyboard/touch where relevant, including loading, empty, error and success states. Verify screenshots, no overflow, readable text, focus, reduced motion and contrast. A static test is not a visual audit.

Check reproducibility, lockfiles, migrations, data integrity and backwards compatibility when affected. Measure performance against a baseline when performance is a goal.

Report commands and actual outcomes, skipped checks and reasons. Do not mark a blocked required check successful. Do not require a browser or heavyweight stack in a simple script repository.
