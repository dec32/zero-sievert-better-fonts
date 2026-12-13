"""Compile a copied-save acceptance fixture WITHOUT launching any game.

Usage: research/.venv/Scripts/python.exe research/tools/prepare_vm_font_acceptance.py
  --package dist/better-fonts
Only prepares a managed loader/data sandbox. No game executable, runtime
assets, player data or saves are copied or accessed. Running it later requires
separate authorization, a copied profile, runtime assets and file-state guards.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import uuid

from workspace import output_path, experiment, sandbox as new_sandbox, copy_file

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from tools.game.paths import game_directory
from loader_sandbox import prepare
from tools.game.gmloader import installation_game_directory, loader_directory, loader_settings
from tools.game.gmloader import validate_log


@experiment
def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game-dir')
    parser.add_argument('--package', type=Path, default=ROOT / 'dist/better-fonts')
    parser.add_argument('--compare-sc', type=Path, metavar='OLD_PACKAGE',
                        help='Run only the mixed SC text comparison against a three-font package')
    parser.add_argument('--force-sharp-2x', action='store_true', help='Research-only 2x capture on desktops too small for a 1440p window')
    parser.add_argument('--native-hud-cache', action='store_true', help='Research control: retain the native HUD capture resolution')
    parser.add_argument('--extra-post', type=Path, action='append', default=[], help='Include an existing companion post script in the isolated runtime check')
    parser.add_argument('--output', type=Path, default=ROOT / 'research/.cache/patch-upgrade/acceptance-prepared.json')
    args = parser.parse_args()
    args.output = output_path(args.output)
    if args.output.exists():
        previous = json.loads(args.output.read_text(encoding='utf-8'))
        if Path(previous['sandbox']).exists():
            raise FileExistsError('Previous prepared workspace still exists; consume or clean it first')
    game = installation_game_directory(game_directory(args.game_dir, require_data=True))
    loader = loader_directory(game)
    original = (loader / loader_settings(loader).get('backupdata', 'backup.win')).resolve()
    if hashlib.sha256(original.read_bytes()).hexdigest() != '23b50da0f238c42267d3892ceac903e5ff5853bfb60f08609c558158049b5165':
        raise ValueError('Require the original 1.5 VM backup')
    workspace = new_sandbox('font-acceptance')
    sandbox = workspace.path
    prepare(game, args.package.resolve(), sandbox, original, loader=loader)
    probe = ROOT / 'research/tools/font_acceptance_probe.gml'
    if args.compare_sc:
        from sc_alignment import prepare_cases
        prepare_cases(sandbox, game_directory(args.game_dir), args.compare_sc.resolve(), args.output)
        # Share the normal isolated-profile and platform-write stubs.
        prefix, marker, _ = probe.read_text(encoding='utf-8').partition('function bf_acceptance_bridge_checks()')
        if not marker:
            raise ValueError('Acceptance preamble changed')
        probe = sandbox / 'sc_alignment.gml'
        probe.write_text(prefix + (ROOT / 'research/tools/sc_alignment.gml').read_text(encoding='utf-8'),
                         encoding='utf-8')
    extra_scripts = {}
    for source in args.extra_post:
        source = source.resolve()
        target = sandbox / 'mods/csx/post' / source.name
        if source.suffix.lower() != '.csx' or not source.is_file() or target.exists():
            raise ValueError('Require a distinct existing companion CSX file')
        copy_file(source, target)
        extra_scripts[source.name] = hashlib.sha256(source.read_bytes()).hexdigest()
    if args.native_hud_cache:
        runtime = sandbox / 'mods/BetterFonts/runtime.gml'
        source = runtime.read_text(encoding='utf-8')
        needle = 'var _k = max(_base, _density);'
        if source.count(needle) != 1:
            raise ValueError('Native HUD cache control no longer matches')
        runtime.write_text(source.replace(needle, 'var _k = _base;'), encoding='utf-8')
    entry = sandbox / 'mods/csx/post/better_fonts.csx'
    entry.write_text(entry.read_text(encoding='utf-8-sig') + '\n'
                     + (ROOT / 'research/tools/font_acceptance_probe.csx').read_text() + '\n'
                     + (ROOT / 'research/tools/capture_probe_errors.csx').read_text(), encoding='utf-8')
    if args.force_sharp_2x:
        with entry.open('a', encoding='utf-8') as script:
            script.write('''
var sharpProbeCode = Data.Code.ByName("gml_GlobalScript_gui_sharp");
var sharpProbeContext = new GlobalDecompileContext(Data);
string sharpProbeSource = new Underanalyzer.Decompiler.DecompileContext(sharpProbeContext, sharpProbeCode,
    defaultDecompSettings ?? Data.ToolInfo.DecompilerSettings).DecompileToString();
const string sharpProbeNeedle = "return max(1, ceil(_scale));";
if (sharpProbeSource.Split(sharpProbeNeedle).Length != 2) throw new InvalidOperationException("Sharp factor fixture mismatch");
var sharpProbeImport = new CodeImportGroup(Data, null, defaultDecompSettings);
sharpProbeImport.QueueReplace(sharpProbeCode, sharpProbeSource.Replace(sharpProbeNeedle, "return 2;"));
sharpProbeImport.Import(true);
''')
    profile = 'bf_font_accept_' + uuid.uuid4().hex[:8] + '/'
    env = os.environ.copy()
    env.update(ZS_FONT_ACCEPTANCE_GML=str(probe),
               ZS_FONT_ACCEPTANCE_PROFILE=profile)
    result = subprocess.run([str(sandbox / 'GMLoader.exe')], cwd=sandbox, env=env,
                            stdin=subprocess.DEVNULL, capture_output=True, text=True,
                            encoding='utf-8', errors='replace', timeout=180)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.with_suffix('.log').write_text(result.stdout + result.stderr, encoding='utf-8')
    validate_log(result.stdout + result.stderr, result.returncode)
    assert not (sandbox / 'ZERO Sievert.exe').exists()
    report = {'sandbox': str(sandbox), 'profile_prefix': profile, 'compile_exit_code': result.returncode,
              'compile_log_validated': True,
              'package_sha256': {str(path.relative_to(args.package)).replace('\\', '/'): hashlib.sha256(path.read_bytes()).hexdigest()
                                 for path in (args.package / 'mods/csx/post/better_fonts.csx', args.package / 'mods/BetterFonts/runtime.gml')},
              'forced_sharp_factor': 2 if args.force_sharp_2x else None,
              'native_hud_cache_control': args.native_hud_cache,
              'extra_post_sha256': extra_scripts,
              'game_launched': False, 'game_executable_present': False, 'player_files_accessed': False,
              'cloud_achievement_stat_writes_suppressed': True, 'runtime_validated': False,
              'next_steps': ['Wait for explicit permission to run a game.',
                             'Copy runtime assets and a closed-game profile into the isolated profile prefix.',
                             'Guard and restore player-root logs/settings; verify original save hashes before restoration.',
                             'Capture font-acceptance.json and screenshot; never deploy instrumentation to the real game.']}
    args.output.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    workspace.retain('Consume with run_vm_font_acceptance.py, or clean explicitly when abandoned')
    print(json.dumps(report))


if __name__ == '__main__':
    main()
