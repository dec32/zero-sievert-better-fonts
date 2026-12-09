# GMLoader Verification

Use this page when a change affects CSX matching, GML imports, generated runtime files, shader resources, serialization, or the production package. It verifies patch construction and output structure; it does not verify the final game image.

## Required inputs

Prepare a repository-outside sandbox containing:

- a matching original `backup.win`;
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

The driver copies the loader environment and package into a fresh temporary directory. It runs the standard flow and a color-builtin alias flow, preserves the real loader support files, and rejects unsafe configuration paths.

## Acceptance criteria

A run passes only when all of the following are true:

- the patch reports explicit completion;
- all six outline roots match and are patched once;
- all three scroll-surface roots receive their paired hooks;
- no script, import, or structural error occurs before completion;
- the serialized output can be read back and contains the expected helpers and shader resources;
- a loader message such as `All good` is supported by the output checks rather than used as the only result.

The only tolerated non-zero exit is the known `Console.ReadKey` failure after every successful write and sanity check. Any earlier error fails the run.

## Output inspection

For an in-memory CSX check that never writes game data:

```powershell
pwsh -NoProfile -File research/tools/check_font_patch.ps1 `
  -OriginalData 'D:\ZERO Sievert\backup.win' `
  -LibraryDirectory 'D:\ZERO Sievert\mods\lib' `
  -PackageDirectory dist/better-fonts
```

This check is useful for CSX structure and adapter matching. Its PowerShell host is not the same as the loader environment, so it does not replace the integration driver.

After a successful write, inspect the patched data again. Confirm that the ordinary bitmap path has no SDF hook, the outline roots contain one entry each, the three surface roots contain paired begin/draw hooks, and only the outline adapters call the SDF core.

## Failure evidence

Keep the loader log, input hash, package identity, and sandbox path for a failed run. A loader may write data after a CSX error, so a written `data.win` is not evidence of a successful patch. Remove temporary test hooks and rebuild the sandbox before using it for another experiment.

The check is complete when the package has passed both the loader flow and serialized-output inspection, or when a failure report identifies the first failing stage and preserves the relevant log.
