# GameMaker Bytecode Inspection

Use this page when a game update breaks parsing or a font patch changes gameplay. Start from the selected loader's original `BackupData`; keep it unchanged. Record its hash, game distribution and tool versions before comparing outputs. Native and VM containers can both look like GameMaker resources, but the native executable does not expose its game logic as VM instructions. Distribution identification is covered in [game layout](game-layout.md).

## Read without the compiler

[bytecode.py](../tools/game/bytecode.py) reads the resource tables directly with the standard library. `read(path)` returns an independent view containing bytes, strings, reference chains, CODE entries and a disassembler. Importing the reader performs no file access. Multiple views can coexist without changing `GAME_DIR` or `ZS_DATA_FILE`.

The research CLI accepts an explicit backup and exact function names:

```powershell
$env:ZS_DATA_FILE = 'D:/SteamLibrary/steamapps/common/ZERO Sievert/VM/backup.win'
research/.venv/Scripts/python.exe research/tools/disassemble.py gml_GlobalScript_ux_hud
research/.venv/Scripts/python.exe research/tools/disassemble.py gamedata_build_languages
```

For a targeted decompiled export, use `research/tools/export_gml_roots.ps1` with `-InputData`, `-LibraryDirectory`, `-ExportDirectory` and `-CodeName`. Put exports in `research/.cache/`. Decompiled source explains behavior; it does not prove that recompiling that source preserves the instructions.

## Layout facts that matter

These are the layouts implemented by the retained reader, based on the retained UndertaleModLib excerpts under `research/sources/undertalemodlib/`. They are not a complete parser for every GameMaker version.

| Structure | Interpretation |
| --- | --- |
| FORM chunks | Four-byte tag, little-endian length and payload. Walk chunk lengths; offsets change between builds. |
| STRG | Absolute pointers lead to length-prefixed UTF-8 records. Name references point four bytes past the record's length word. |
| CODE | Entries contain name, length, argument/constructor metadata, a signed relative bytecode address and a child offset. Closures can share a root's bytecode base. |
| FUNC | Reference chains start four bytes before the recorded address; each next delta is the low 27 bits of the operand word. |
| VARI | Twenty-byte records carry name, instance/scope metadata, occurrence count and first reference. Inspect both table metadata and the instruction receiver. |
| Direct call | Opcode `0xD9` identifies a direct call; the low 16 bits hold its argument count. A function reference pushed as a value is a different operation. |

An instruction is not always four bytes: pushes can have four- or eight-byte payloads, calls have an operand, and some break instructions have an extra word. Follow the decoder's instruction length. To inspect a closure, select its CODE entry; to inventory the entire root, use the reader's `whole_root=True`. A root's printed prefix alone can miss the functions declared inside it.

Compare symbolic references and relative control flow rather than absolute file offsets. A successful parse is not validation of native-code behavior, and an unknown opcode or missing table must stop the investigation rather than be skipped.

## Gameplay failures after a successful compile

The critical observed failure was `Unexisting room number: -1` during lazy HUD construction. Source recompilation changed the struct field receiver from `Self (-1)` to `Builtin (-6)`: assigning a cache field named `room` became an engine room change. The menu worked because that constructor had not run yet. A HUD-only repair missed the same problem in the quest cache. [The preservation evidence](../research/evidence/bytecode-patch-upgrade-2026-12-12.json) records the transition to instruction-level call replacement.

For a suspected field-binding failure:

```powershell
research/.venv/Scripts/python.exe research/tools/audit_hud_room_binding.py `
  --data '<candidate-data.win>' --root gml_GlobalScript_ux_quest_hud `
  --output research/.cache/room-binding.json

.venv/Scripts/python.exe tests/support/audit_patch_semantics.py `
  --original '<existing-backup.win>' --patched '<candidate-data.win>' `
  --output research/.cache/semantics.json
```

Inspect `room` writes against the original, then run the full audit: one corrected field does not prove the rest of the file is intact. The formal audit checks direct-call targets, instruction signatures, argument counts, CODE metadata and per-function variable bindings. Its allowlists are the acceptance contract. Extend them only after inspecting the new input, not to suppress an unexplained mismatch. [Patch implementation](font-patching-and-rendering.md#compiler-compatibility) defines the production boundary.

When the loader fails before compilation, first separate resource-format support from patch matching. On the recorded 2026.1 input, the old parser's negative-position error originated in OBJT counting after the object Managed field disappeared. Updating the compatible parser/framework pair was required; changing font matchers could not fix that failure. Pinned versions and native-entry investigation are in [version migration](game-version-migration.md).

## Find the rendering boundary before changing a font

Missing substitutions and low-resolution caching are different failures. Scan both `color` and `colour` native spellings, direct calls and function references with `audit_text_coverage.py`. A callable registered with UI/Catspeak can bypass a direct-call rewrite. A font handle can be correct while its pixels are already lost in a low-resolution HUD surface. Follow the last font setter, GUI dimensions, target surface, transform and final composition using [text rendering paths](text-rendering-paths.md).

For runtime confirmation, use the current [VM acceptance fixture](verification-runtime.md), including a copied-save load that constructs the HUD. Static call coverage, a successful serialization, or a main-menu screenshot does not establish gameplay or image acceptance.
