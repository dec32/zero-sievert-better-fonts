# Project guidance

Do not edit README.md unless the user explicitly asks.

Find relevant project documentation by topic directly in docs/. Use the directory tree as the index; do not maintain a separate document catalog.

Read the relevant docs before making changes, and keep them up to date.

Keep active font names and build parameters in sources.toml and recipes/. Keep font-specific selection rationale in docs/font-selection.md; other guides should describe regional bases and overlay roles and link to the configuration instead of repeating the current font lineup. Recipe examples should use generic source aliases. Historical evidence and experiment descriptions retain their original font identities; changing a recipe does not update or revalidate those results.

Replace obsolete conclusions rather than appending revision logs, old plans, or full snapshots. Code and configuration determine behavior; docs/project-status.md records only evidence-supported verification scope. Keep raw evidence in research/evidence/ and rely on Git for ordinary document history.

research/ is for project research and experiments of any kind, not only reverse engineering. Keep generated dependencies and caches out of Git. Build and test dependencies belong to .venv/ with requirements.txt. Research has its own independent research/.venv/ and research/requirements.txt; production tools must not depend on that environment; keep disposable local artifacts in .cache/ or external experiment directories, separate from authored research materials.

Do not edit user-authored notes unless explicitly requested.
