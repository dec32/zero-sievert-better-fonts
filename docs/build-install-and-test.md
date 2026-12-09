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

Pass `--game-dir` when the game is not found automatically. The tools also accept a non-empty `ZS_GAME_DIR`. Direct Python commands do not load `.env`.

The build writes `dist/better-fonts/` and `dist/better-fonts.zip`. Both contain the same payload: `mods/`, generated language configuration, runtime files, `outline.bin`, and the SC, TC, and JP fonts. They do not contain the loader, development tools, game data, Python, or FontTools.

The production recipe is [recipes/kosugi.toml](../recipes/kosugi.toml). Generated configuration belongs in `dist/`; edit `sources.toml` or a recipe when the input or build behavior needs to change.

`just install` builds, validates the package, deploys it, and runs GMLoader. It does not start the game. The installer records its files in `mods/BetterFonts/install-manifest.json`, removes a previous Better Fonts installation before copying, and protects files outside its manifest. A missing loader or invalid package must fail before the previous installation is removed.

## Uninstall

```powershell
just uninstall
```

The direct form is:

```powershell
.venv/Scripts/python.exe tools/uninstall.py --game-dir 'D:\SteamLibrary\steamapps\common\ZERO Sievert'
```

Uninstall reads the manifest, removes only recorded files and empty project directories, and can be run repeatedly. It does not remove shared `mods/` content or modify `data.win`. After removing files, run GMLoader from the matching backup to rebuild a `data.win` without Better Fonts.

## GitHub release

```powershell
just release
.venv/Scripts/python.exe tools/release.py github --game-dir 'D:/SteamLibrary/steamapps/common/ZERO Sievert'
```

Release requires GitHub CLI authentication and release permission. It rebuilds the package, removes the previous `nightly` release and tags, then uploads `dist/better-fonts.zip`. It does not commit, push, upload to Nexus, or upload to Steam Workshop. Commit and push the intended source changes before publishing.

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
