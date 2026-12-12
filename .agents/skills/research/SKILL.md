---
name: research
description: Manage workspace files, caches, and backups when conducting research or running experiments in a repository.
---

## Where research belongs

Keep research under the repository's `research/` directory: reusable scripts in `tools/`, retained evidence in `evidence/`, and disposable files, downloaded inputs, environments, and experiment outputs in ignored locations such as `.cache/` and `.venv/`. Follow project conventions for current conclusions. Reuse existing research tools before creating new ones.

## Cache and backup control

Give each experiment an owned workspace under `research/.cache/`; use it instead of the system Temp directory. Check available space before large copies, set a storage budget, and stop before exceeding it. Reuse valid cached inputs and remove obsolete outputs rather than accumulating full copies on retries.

**Use GMLoader's existing `backup.win` whenever it satisfies the experiment's original-data or recovery needs. Do not duplicate it or build a separate backup mechanism for the same purpose.** Treat the installed backup as a read-only input. Additional backups require a concrete recovery need that `backup.win` does not cover, such as player saves.

Delete temporary workspaces on success or failure after retaining necessary evidence. For workflows split across commands, retain the workspace only until the consuming step finishes. Delete recovery backups only after restoration is verified; preserve and report them if recovery fails. Explicitly retained workspaces must have a stated purpose and cleanup condition. Cleanup must verify ownership and exclude active workspaces, original inputs, and unresolved recovery backups. Report any remaining disposable files and their size.
