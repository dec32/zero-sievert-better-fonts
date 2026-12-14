# Development Build, Install, and Release

Use this page for normal repository work: prepare the production environment, build a package, install or remove it, and publish a GitHub release. Use the verification pages for GMLoader integration, runtime checks, and research experiments.

The supported input, version scope, and accepted evidence are listed in [project status](project-status.md). Player installation instructions remain in the [README](../README.md#install).

## Environment

Production commands use Python 3.12+, the root `.venv/`, and `requirements.txt`. Prepare them from the repository root:

```powershell
just setup
```

The build needs network access or valid font caches and a local ZERO Sievert installation containing the original language and font inputs. Shader compilation needs Windows `d3dcompiler_47.dll`; it does not need the Windows SDK or `fxc.exe`. Runtime checks need a matching ZERO Sievert GMLoader installation.

Research commands use `research/.venv/` and `research/requirements.txt`. Production commands do not depend on that environment.

## Build and install

```powershell
just build
just install
```

The equivalent direct commands are:

```powershell
.venv/Scripts/python.exe tools/build.py
.venv/Scripts/python.exe tools/install.py
```

Pass `--game-dir` when the game is not found automatically. The tools also accept a non-empty `GAME_DIR`. Direct Python commands do not load `.env`.

`just install` recursively finds `GMLoader.ini` below the game installation and requires `GMLoader.exe` beside it. It skips linked directories. Starting from a VM directory still searches from the installation root. For Game 1.5, it follows `GameData` to select `VM/data.win`, even when Steam discovery returns the root. It prints the executable and target data paths before deployment. Multiple installations require an explicit `--loader-dir`; an explicitly selected game still restricts the data target to that game or its VM directory.

Explicit VM paths remain available for direct commands:

```powershell
.venv/Scripts/python.exe tools/build.py --game-dir 'C:/Program Files (x86)/Steam/steamapps/common/ZERO Sievert/VM'
.venv/Scripts/python.exe tools/install.py --game-dir 'C:/Program Files (x86)/Steam/steamapps/common/ZERO Sievert/VM'
```

For a standalone loader outside the game tree, or to select one of several instances:

```powershell
.venv/Scripts/python.exe tools/install.py --loader-dir 'D:/Tools/GMLoader'
python tools/uninstall.py --loader-dir 'D:/Tools/GMLoader'
```

With only `--loader-dir`, the INI supplies `GameData` without Steam discovery. A non-empty `GAME_DIR` remains an explicit game selection and validates that target. For example, `$env:GAME_DIR = 'D:/SteamLibrary/steamapps/common/ZERO Sievert'` applies to build, installation, release and research tools.

GMLoader.ini controls deployment. The installer resolves relative paths from the folder containing the INI and also accepts absolute paths.

- `ModsDirectory` contains one `BetterFonts/` directory with all three fonts, the generated configuration, runtime GML, shader, version and one ownership manifest.
- `ImportPostCSX` receives the single `better_fonts.csx` entry. Both paths are tracked by the same manifest.
- `GameData` and `BackupData` select the game files for compilation, for example `../VM/data.win` and `../VM/backup.win`. The installer creates no additional resource tree beside them.

Keep post-CSX compilation enabled. During compilation the CSX resolves each packaged font against the configured mods folder and embeds its absolute path into the language configuration in `data.win`. Run GMLoader again after moving the mods folder. Select Legacy VM in Steam. See [migration and verified limits](game-version-migration.md).

The build writes the development payload to `dist/better-fonts/mods/` and the player archive to `dist/better-fonts.zip`. The ZIP prefixes every payload path with `VM/`: merging it into the game installation places the resources in `VM/mods/BetterFonts/` and the entry at `VM/mods/csx/post/better_fonts.csx`. The development installer continues to use the unprefixed payload and follows the selected loader's INI, including custom paths.

The payload contains `mods/BetterFonts/VERSION`, plus the generated language configuration, runtime files, `outline.bin`, and the regional fonts. `VERSION` contains the complete dated package version and a trailing newline. The version file is installed and tracked with the other mod resources, and removed on uninstall. Neither output contains the loader, development tools, game data, Python, or FontTools.

The production recipe is [recipes/kosugi.toml](../recipes/kosugi.toml). Generated configuration belongs in `dist/`; edit `sources.toml` or a recipe when the input or build behavior needs to change.

`just install` validates the package and destinations, deploys the files, then runs GMLoader without starting the game. The manifest stays in `installing` state until compilation succeeds. Copy or compiler errors trigger restoration of the previous owned mod files. This recovery covers the package only. GMLoader manages the game data and backup. The runner restores the original auto-start setting on success, failure or timeout.

Version-1 manifests are accepted in their original layout. A changed entry location that disagrees with ownership fails before replacement. When upgrading from the former two-directory layout, the installer checks the paired manifests against the INI target and removes the old runtime copy only after successful compilation. Unrelated files remain in place.

## Uninstall

```powershell
just uninstall
```

The direct form is:

```powershell
.venv/Scripts/python.exe tools/uninstall.py --game-dir 'D:\SteamLibrary\steamapps\common\ZERO Sievert'
```

Uninstall uses the selected loader's INI and the manifest under `ModsDirectory/BetterFonts/`. It also recognizes paired manifests from the former split layout. It removes owned files and empty project directories and can be run repeatedly. With `--loader-dir`, the INI is sufficient even if the loader EXE, game EXE or target data has been removed. If no loader INI is found, it recursively recovers local manifests and recognizable older installations below the game tree, skipping links. External post directories require the original INI. Shared mod files and `data.win` remain intact. Run GMLoader from the matching backup to rebuild a `data.win` without Better Fonts.

## GitHub release

```powershell
just release
.venv/Scripts/python.exe tools/release.py github --game-dir 'D:/SteamLibrary/steamapps/common/ZERO Sievert'
.venv/Scripts/python.exe tools/release.py --dry-run
```

Release identity lives in [release.toml](../release.toml): `version` is the mod's base version and `game_version` is its intended game compatibility target. The local calendar date is generated at release time. With base `1.0.0`, target `1.5.0` and date 2026-12-12, the release title is `1.0.0-dev.20261212+zs1.5.0` and its tag is `v1.0.0-dev.20261212+zs1.5.0`. Asset naming remains `better-fonts.zip`. The same version string is written into `mods/BetterFonts/VERSION` and used as the release title; publication passes the computed version into the build so a date rollover cannot change the package identity.

The release script reads the installed `Modding Documentation/Start.html` version label and rejects a mismatch with the configured target. An explicit `VM/` input uses its own document, falling back to the parent document only if absent. If older documentation has no version label, the configured target is used and reported as unverified by this check. This is the documentation's declared game version, not proof that it was updated for every hotfix. EXE metadata and Steam build IDs are not substituted for the game's semantic version. Do not use the historical research input record as release configuration.

`--dry-run` prints the computed title, tag, source commit and detected documentation version without building or contacting GitHub. Actual publication requires a clean working tree, GitHub CLI authentication, and an already pushed source commit. It rebuilds the package and uses `gh release create --target <HEAD SHA>` to create the release and missing remote tag at that exact commit. Development builds retain their `-dev` version names but are published without the GitHub prerelease flag and explicitly marked Latest. The README download points to `/releases/latest/download/better-fonts.zip`, so each successful release updates the fixed download URL. Release creation never deletes or replaces existing tags or releases. The format permits one release per local day, base version and game target; a duplicate tag fails rather than overwriting a release.

The script does not commit or push source changes, create a local tag, upload to Nexus, or upload to Steam Workshop. Fetch the remote tag afterward with `git fetch --tags origin` if needed. SemVer treats the `+zs...` suffix as build metadata, so it identifies the game target but does not affect version ordering. See the [GitHub CLI release behavior](https://cli.github.com/manual/gh_release_create) and [SemVer specification](https://semver.org/spec/v2.0.0.html#spec-item-10).

## Offline checks

```powershell
just test
git diff --check
```

`just test` runs repository regression tests, builds the release package, and runs the isolated GMLoader integration check. The integration portion needs Windows, a matching original backup, GMLoader, and the required loader support files. See [GMLoader verification](verification-gmloader.md) for its acceptance rules.

For repository-only regression tests:

```powershell
.venv/Scripts/python.exe -m unittest discover -s tests -v
```

These tests cover build and package behavior, font and configuration contracts, installation manifests, repeated uninstall, failure recovery, and path isolation. They do not prove game rendering.

The JavaScript rendering checks use Node from `PATH`, or `.venv/node/node.exe` when present. Without either, those checks are skipped; record the skip count when reporting a regression run.

## Clear caches

Stop builds and research commands before cleanup. From the repository root:

```powershell
python tools/clean.py --dry-run
just clean
```

`just clean` removes only `.cache/` and `research/.cache/`, including cached downloads, old specimens and finished or explicitly retained research fixtures. It preserves both virtual environments, `dist/`, authored research/evidence and installed game files. The next build may need to download and rebuild fonts. Cleanup checks both trees before deleting anything and refuses linked paths, workspace locks, active runs and unresolved player recovery. Resolve interrupted research through the [workspace recovery command](research-reproduction.md#workspace-and-recovery-lifecycle) first. This command does not clean Windows Temp.

## Managers and Workshop

MO2 and Vortex must deploy the mod and run GMLoader from the same manager environment. Do not combine manager deployment with manual copying or the repository installer. After changing or disabling a managed installation, update deployment and rebuild from the same profile.

Workshop installation and automatic updating are only a design proposal. See [Workshop release and auto-update design](workshop-auto-update-design.md). They have not passed end-to-end acceptance.

## When a build changes

After changing a source, recipe, runtime helper, shader, or language policy:

1. Run the production build.
2. Run repository regression tests.
3. Run the GMLoader verification when patch structure or generated payload changes.
4. Run the relevant runtime check when rendering, layout, language, or installation behavior changes.
5. Update [project status](project-status.md) only with evidence from the completed checks.

The step is complete when the changed artifact has passed its applicable check and the recorded evidence names the exact input, scope, and remaining limits.
