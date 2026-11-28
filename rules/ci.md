# CI resource policy

Run local checks before pushing. Prefer one workflow per logical check group, cancel superseded runs and avoid duplicate push plus PR pipelines. Use read-only permissions by default, short timeouts, deterministic dependencies and scoped caches. Upload diagnostic artifacts only on failure or explicit request, usually retain 1–3 days. Avoid duplicate builds and unneeded OS matrices.

Keep required status checks reliable: do not path-filter away a required workflow. Put conditional expensive work inside a stable gate. Do not silently skip security, integration or browser checks required by the change. Use scheduled expensive scans only when justified. Never trade correctness for minutes.
