# Security and privacy

Never commit credentials, real user data, tokens, local environment files or private chat material. Provide redacted examples. Use least privilege, explicit authorization, validated input, safe error messages and trusted dependency sources.

Review secrets and dependencies with Gitleaks and applicable vulnerability scanners (Trivy for container/filesystem scans). Review licenses and attribution before importing code, images or skills. Preserve original notices and license conditions. Pin trusted CI actions to reviewed full commit SHAs. Never execute unreviewed downloaded skills, hooks or scripts.

CI for untrusted PRs must not expose secrets or elevated write permissions. Avoid pull_request_target with untrusted checkout. Keep deployment approval separate from CI.
