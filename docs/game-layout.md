# Installed Game Layout

The read-only inspection on 2026-12-12 found Steam build `27326069`, depot `1782121` manifest `5026752691418931828`. Bundled documentation identifies Game 1.5.0 / Mod API 5; the later isolated VM startup also displayed version 1.5.0. Exact hashes, chunk offsets and comparison results are in [layout evidence](../research/evidence/game-layout-2026-12-12.json).

## Native and VM distributions

Relative to the Steam installation directory:

```text
ZERO Sievert.exe             native executable, 85,620,224 bytes
data.win                    resource container, 243,515,994 bytes
options.ini                 includes [LLVM-WINDOWS]
ZS_vanilla/
  gamedata/                 JSON, including languages.json
  languages/                translation CSVs and language fonts
  fonts/                    shared title font
  ui/                       external UI declarations
DLC/
Modding Documentation/
VM/
  ZERO Sievert.exe           VM executable, 7,780,864 bytes
  data.win                  bytecode and resources, 254,909,530 bytes
  options.ini
  ZS_vanilla/
  DLC/
  Modding Documentation/
```

The root `data.win` remains a GameMaker `FORM` container with script metadata, fonts, shaders, textures, objects, rooms and audio. It has no `CODE`, `VARI` or `FUNC` chunks. `VM/data.win` contains all three; its `CODE` chunk has 17,214 entries and occupies 9,278,984 bytes including its internal data. Both have 15,755 script metadata entries and 17 font resources.

The missing bytecode, LLVM configuration and root executable's much larger PE `.text` section support the conclusion that the root distribution uses YYC native compilation: game logic is compiled into the executable while assets remain in `data.win` and external files. Individual native functions were not disassembled.

The two `ZS_vanilla` trees contain 234 files each, the two DLC trees 1,674 each, and the documentation trees 583 each. All relative paths and file contents matched byte for byte. The external language and font inputs therefore remain available in both distributions.

## Better Fonts compatibility boundary

The current [patch implementation](font-patching-and-rendering.md) imports GML and rewrites existing bytecode roots. The root native container lacks that patch surface; writing GML into a resource container cannot replace the native functions already compiled into the executable.

The VM distribution retains the bytecode patch surface. Updating the parser and Better Fonts matchers restored compilation and isolated main-menu startup. The current deployment and native bootstrap boundary are documented in [game-version migration](game-version-migration.md).

The initial inspection found root loader files from an earlier installation. They were not part of the new Steam distribution. After the VM port passed verification, those root loader bootstrap files were archived and removed, and the mod resources were installed in `VM/mods/`, with loader binaries/configuration grouped in root `GMLoader/`. The native executable and resource container remain unchanged. `backup.win` appeared in the first root inventory but was absent on subsequent open; it was not used as a new-version input.

## Loader experiments and migration options

### Configurable paths, no automatic distribution selection

The [inspected upstream main flow](https://github.com/Senjay-id/GMLoader/blob/b1ec3471b7467852382694fbdaed32f1021286cc/GMLoader/Program.cs) reads `GameData`, `BackupData` and `GameExecutable` from the INI. It does not select the VM distribution automatically or translate GML patches into native executable hooks. The default `GameData=data.win` is configurable, not hardcoded.

In an isolated copy, `GameData=VM/data.win` and `BackupData=VM/backup.win` made the installed loader hash and back up the VM input while leaving a root `data.win` untouched. The analogous launch target would be `GameExecutable=VM/ZERO Sievert.exe`; the source sets the launch working directory from that path. Launch was disabled in every experiment and this launch configuration has not been tested. Patching VM data requires running the matching VM executable; the root native executable does not become bytecode-based by replacing its resource file.

### Observed failure stages

Four runs used copies outside the repository, with loader dependencies, definitions, standard support scripts and the existing Better Fonts payload. `AutoGameStart=false`, `AutoDeleteBackup=false`, and `CheckHash=true` remained set. No game executable was copied. [Experiment evidence](../research/evidence/gmloader-distributions-2026-12-12.json) records hashes, configuration, console output and retained sandbox locations.

| Input | Hash configuration | First failure |
| --- | --- | --- |
| Root native `data.win` | Installed 1.4.13 hash | Hash mismatch, no backup or data write |
| `VM/data.win` via explicit paths | Installed 1.4.13 hash | Hash mismatch, root data unchanged |
| Root native `data.win` | Measured native hash, diagnostic only | Backup created; `UndertaleIO.Read` fails with `Non-negative number required. (Parameter 'value')` |
| `VM/data.win` via explicit paths | Measured VM hash, diagnostic only | VM backup created; same read failure; root data unchanged |

The diagnostic hash changes identify the stage after the version guard; they do not validate compatibility or authorize deployment. All target and live input SHA-256 values remained unchanged. The loader did not reach CSX execution, so these runs establish neither a Better Fonts matcher failure nor a successful patch. The trailing redirected-console `Console.ReadKey` exception is secondary to the hash/read failure.

A separate direct read with the installed `UndertaleModLib.dll` reproduced the error. Its stack enters `AdaptiveBinaryReader.SwitchReaderType`, then `FileStream.set_Position`, through `UndertaleReader.ReadUndertaleData`. The old parser's object-counting failure is masked by this reader-switch exception: GameMaker 2026.1 removes the older OBJT Managed field. UMT 0.9.2.0 reads the input successfully. The fork now uses that parser and matched dependencies; see [the completed VM adaptation](game-version-migration.md#vm-responsibilities). Updating an INI path or hash alone is insufficient.

The initial diagnostic requires the original old loader bundle and an unmodified installation layout (the old root loader was subsequently archived). With those inputs and an existing built payload, reproduce using the independent research environment:

```powershell
research/.venv/Scripts/python.exe research/tools/probe_gmloader_distributions.py
```

The probe reuses the integration sandbox preparation, keeps full logs under ignored `.cache/gmloader-distributions/`, and retains external sandboxes for diagnosis. It does not use the fixed-input acceptance driver to claim a new supported version.

### Modding the native distribution

| Route | Application to Better Fonts | Remaining validation |
| --- | --- | --- |
| Official Catspeak scripts and language API | Register a selectable language with CSV and TTF through `LanguageCreate`, then set its six sizes and offsets. This is the first candidate for a basic native-compatible font package. | Current CSV format, coverage, language lifecycle, rendering and reload behavior. Re-registering existing IDs is not documented as a supported replacement mechanism. |
| External font/configuration changes | The native build still reads external language/font inputs. A copied installation can test a replacement TTF or configuration before a packaged API implementation. | Runtime load path, layout and title-font behavior; direct vanilla changes are overwritten by game updates. |
| VM plus an updated loader/parser | Retains the bytecode patch model and may preserve more of the existing GML implementation. | Compilation, serialized checks and isolated Chinese menu startup passed. Full game pages and Sharp scaling remain open; this does not support the native executable. |
| Aurie + YYToolkit runtime hooks | Candidate for keeping native compilation while replacing font selection, measurement/drawing and higher-level outline/surface behavior. | Aurie extension-interface capture and late named-index resolution passed on a copy. YYToolkit 5 bootstrap search failed. Target addresses/ABIs, method access, shader resources and full rendering remain unverified. |

The bundled primary references are `Functions/Languages/LanguageCreate.html`, `LanguageSetFontSizes.html`, `LanguageSetFontOffsets.html`, `Functions/Drawing/DrawSetFont.html`, and `Example/Example 41 Language Pack.html` under `Modding Documentation/`. The language-pack example itself notes that it has not been confirmed since the CSV format changed. The documented capabilities and rendering limits are detailed below.

[YYToolkit's architecture documentation](https://github.com/AurieFramework/YYToolkit/wiki/Next:-Understanding-the-Aurie-ecosystem) describes runtime access to GameMaker through Aurie. Its [hooking guide](https://github.com/AurieFramework/YYToolkit/wiki/Guide:-Hooking-game-functions) documents separate native signatures for built-ins and game scripts, resolving targets with `GetNamedRoutinePointer` and detouring through `MmCreateHook`. The standalone framework bootstrap did not yield a usable interface in our recorded tests; an alternative extension-interface capture did. See [native entry evidence and remaining work](game-version-migration.md#native-entry-point).

For a native port, interface capture and log-only name/index resolution are established on the recorded build. Next resolve the actual hook addresses and prove a font-selection change with matching text measurement before porting drawing, outline and surface behavior. Existing font construction and metrics can remain useful inputs, but the CSX/GML patch installer cannot be reused as a native hook implementation. Static executable patches are another technical possibility, but require locating native code and maintaining version-specific addresses or signatures; no such patch was investigated here.

### Bundled official API coverage

The [documentation audit](../research/evidence/official-mod-api-2026-12-12.json) uses the bundled version history and explicit availability labels. There is no retained old official documentation tree for a literal file diff. Relative to the project's API 3 baseline, API 4 adds co-op support and API 5 adds the areas below. There are 113 function-reference pages explicitly marked available from API 5; this is a page count, not a complete count of new functions or hooks.

| Area | Documented extension points |
| --- | --- |
| UI and input | Text, wrapping, measurement, font loading, shapes, `draw_gui`, GUI object callbacks, keyboard text, pointer coordinates, player input lock, main-menu buttons |
| Player and inventory | Money, health, stamina, bleeding/wounds, modifiers, position, visibility, camera, faction reputation, inventory add/remove, quick slots, stash pages, per-item data |
| Gameplay filters | Stat drain, item stats and weight, item routing, tooltip lines, raid item restrictions, player/item appearance; callbacks return a replacement value before the game uses it |
| NPCs and combat | NPC health/damage, AI targets/traits/training, movement, boss bars, loadouts, visibility, barks/dialogue answers, hit decisions, mines, grenade drawing, firing/aiming/ammo and player damage |
| World and quests | Hideout interactables, tiles and solids, weather, time, quest rewards/factions/chains, script objectives and objective completion |
| Audio and script utilities | Stop sounds, volume/pitch, playback queries, functioning loop arguments, string operations and JSON parsing/serialization |
| Co-op (API 4 plus API 5 additions) | Events and decision filters, messages/shared state, replicated mod objects, host calls, modes/teams/PvP, up to 16 players when allowed by a mode, UI hooks; API 5 adds own-save modes, quick-match, ready checks and opt-in Steam host migration |
| Reporting and network | Mod logs, problem ZIPs, user-approved reports and declared HTTPS text fetches, with documented permission and rate/size limits |

For text mods, API 5's `LanguageAddStrings` can override an existing descriptor while the mod is loaded. It reapplies rows on language changes and removes them on reload. English rows provide fallback text. `Translate`, `LanguageGetCurrent` and `language_changed` support localized mod UI. `LanguageCreate` and the size/offset functions remain documented, but their individual pages do not establish that they were newly added in API 5.

`FontLoad` accepts TTF/OTF files inside the mod directory, sizes 6–128 and character ranges through 65535, with at most 16 loaded fonts per mod. Fonts are released on mod reload. `DrawSetFont` explicitly changes only that mod's drawing state; `DrawText` restores draw state afterward. Screen drawing uses logical 1920×1080 coordinates. No public global text interception, shader, surface or texture-filter API was found in the inspected HTML corpus. These are documentation limits, not a runtime proof that every possible workaround is impossible.

The official `.script` language is Catspeak, with explicitly exposed functions and hooks. `ScriptExecute` executes the mod's own scripts or names exposed with `ScriptExpose`; it does not document arbitrary internal GML replacement. A callback cannot capture surrounding `let` locals, so the current GML helper cannot simply be copied into `init.script`.

Co-op world changes run on the host and player changes on that player's machine. Cosmetic `coop=client` mods have a restricted set of filters. Added fonts, modifiers, menu buttons and world additions have reload/room lifecycle rules. These restrictions must be checked when packaging a mod even when it uses only official APIs. This audit did not launch any example or accept any new runtime behavior.
