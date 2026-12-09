# Workshop Release and Automatic Update Design

This page describes an unimplemented Windows installation design. It is separate from the current installer and must not be read as an accepted feature.

## Workshop package

The package would contain `meta.ini`, `icon.png`, `init.script`, `install.cmd`, `install.ps1`, and the built mod payload. Steam would download and update the files; the installer would deploy the payload to the game directory and run GMLoader. Workshop does not automatically discover this entry.

`init.script` would explain the first install but would not run an external program. The installer would read its payload from its own directory, locate the game through the Steam library list or an explicit path, and keep local logs and state under `%LOCALAPPDATA%/BetterFonts/`. Deployment would use the existing manifest format.

## First install and loader download

The player would run `install.cmd` after closing the game. The PowerShell installer would check for a compatible GMLoader and, if absent, download the project-supported ZERO Sievert release, verify SHA-256, and extract it to the game directory. It would never silently replace an existing loader.

The official download URL, release version, and checksum must be established before implementation. If the official source requires login or becomes unavailable, the installer would open the download page and ask for a local file. A generic GMLoader build is not a substitute for the supported game-specific release.

Before deployment the installer would validate package integrity, file conflicts, and game state, then deploy from the manifest and run GMLoader with automatic game start temporarily disabled. Hash checking would remain enabled.

## Launch-time updates

The first install would offer an opt-in Steam launch wrapper. The wrapper would preserve existing launch arguments and perform this flow:

```text
Steam downloads a Workshop update
  -> wrapper validates the package
  -> changed package is deployed from the manifest
  -> GMLoader recompiles and the output is checked
  -> the successful version and file fingerprints are recorded
  -> the original game command runs
```

The wrapper would use a mutex, keep the previous working deployment, and preserve logs on failure. A game update would require a compatible GMLoader and original backup; disabling hash checks would not be an update strategy. MO2 and Vortex would remain responsible for their own deployment and would not be combined with this wrapper.

## Uninstall boundary

An uninstall entry would remove Better Fonts by manifest, run GMLoader to rebuild the remaining game data, and remove the project's Steam launch wrapper and local components. It would leave the shared GMLoader installed for other mods.

Unsubscribing would not invoke the installer. The first version would require the player to run the uninstall entry and would not install a resident watcher or WMI subscription. Automatic unsubscribe cleanup remains unimplemented.
