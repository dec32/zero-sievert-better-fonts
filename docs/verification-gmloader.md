# GMLoader Verification

Use this page when a change affects CSX matching, GML imports, generated runtime files, shader resources, serialization, or the production package. It verifies patch construction and output structure; it does not verify the final game image.

## Required inputs

Point the integration driver at an installation containing the following inputs; it constructs its disposable sandbox under `.cache/gmloader-tests/`:

- a recognized original `backup.win` (currently the recorded 1.4.13 or 1.5.0 VM input), with the matching loader hash setting;
- the locally installed GMLoader and its complete `GameSpecificData`;
- the original builtin, after, and ZERO Sievert support scripts;
- the current production package;
- `AutoGameStart=false`, `AutoDeleteBackup=false`, and `CheckHash=true`.

Do not use an already patched `data.win` as the original input. Do not disable hash checking to make an incompatible input pass.

## Run the integration check

```powershell
just test
```

For a direct run after building:

```powershell
.venv/Scripts/python.exe tools/build.py
.venv/Scripts/python.exe tests/check_gmloader.py
```

The driver recursively discovers loader directories and follows the INI data/mod-input paths before copying the loader environment and package into a fresh temporary directory. It uses the complete definitions and the installed support files, with no game executable or save data. It runs the standard flow and a color-builtin alias flow, preserves the real loader support files, and rejects unsafe configuration paths. Install/uninstall command checks separately cover independent resource/post locations and retained ownership; see [installer evidence](../research/evidence/installer-paths-2026-12-12.json).

## Acceptance criteria

A run passes only when all of the following are true:

- the patch reports explicit completion;
- all six outline roots match and are patched once;
- all three scroll-surface roots receive their paired hooks;
- no script, import, or structural error occurs before completion;
- the serialized output can be read back and contains the expected helpers and shader resources;
- an independent raw-bytecode audit finds only approved call-target changes outside the eleven structural roots;
- untouched CODE metadata and all original argument/constructor flags match;
- structural roots retain original variable bindings within each function/closure scope;
- named HUD/quest/registration adapters retain optional-call argument counts; all six scoped quest capture calls must be intercepted;
- a loader message such as `All good` is supported by the output checks rather than used as the only result.

The runner requires exactly one write confirmation before the exit prompt. It accepts both `Game Data has been recompiled` and GMLoader 1.1.0's `Game Data has been written`. The only tolerated non-zero exit is the known `Console.ReadKey` failure after every successful write and sanity check. Any earlier error fails the run.

## Output inspection

For an in-memory CSX check that never writes game data:

```powershell
pwsh -NoProfile -File tests/support/check_font_patch.ps1 `
  -OriginalData 'D:\ZERO Sievert\backup.win' `
  -LibraryDirectory 'D:\ZERO Sievert\mods\lib' `
  -PackageDirectory dist/better-fonts
```

This check is useful for CSX structure and adapter matching. Its PowerShell host is not the same as the loader environment, so it does not replace the integration driver.

After a successful write, inspect the patched data again. Confirm that the ordinary bitmap path has no SDF hook, the outline roots contain one entry each, the three surface roots contain paired begin/draw hooks, and only the outline adapters call the SDF core.

## Failure evidence

Keep the loader log, input hash, package identity, and failure report for a failed run. The integration driver removes its sandbox on both success and failure unless `--keep-sandbox` is explicitly supplied; retained copies live beside their reports under `.cache/gmloader-tests/`. A loader may write data after a CSX error, so a written `data.win` is not evidence of a successful patch. Remove temporary test hooks and rebuild the sandbox before using it for another experiment.

A font-only audit of an installed multi-mod bundle also reports other mods' intentional changes. Retain that strict result, identify the companion scripts and their source hashes, and reproduce the complete bundle in an isolated loader with automatic launch disabled. The [current companion check](../research/evidence/hud-rendering-repair-2026-12-12.json) matches the installed file byte for byte and separately runs the copied-save fixture with `better_mousewheel.csx`. Its known movement-script difference is not added to the font patcher's preservation exceptions.

The check is complete when the package has passed the loader flow, serialized-output inspection and semantic-preservation audit, or when a failure report identifies the first failing stage and preserves the relevant log.
