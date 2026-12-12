"""Exercise a locally published GMLoader and Better Fonts on new VM data.

Run with research/.venv Python, --loader-dir ../GMLoader/.cache/publish and
--package research/.cache/vm-migration/package. Uses managed sandboxes, never the live
installation. Verifies successful output, CSX failure preservation, after-CSX
rollback, and explicit rejection of native data. Keeps full logs in --output.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

from workspace import output_path, experiment, sandbox as new_sandbox, copy_file, copy_tree

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from tools.game.paths import game_directory
from loader_sandbox import prepare, use_backup
from tools.game.gmloader import validate_log


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


@experiment
def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--loader-dir', type=Path, required=True)
    parser.add_argument('--package', type=Path, required=True)
    parser.add_argument('--output', type=Path, default=ROOT / 'research/.cache/vm-migration/fork')
    parser.add_argument('--keep-workspace', action='store_true', help='Retain the fixture for targeted diagnostics; clean when done')
    args = parser.parse_args()
    args.output = output_path(args.output)
    args.output.mkdir(parents=True, exist_ok=True)
    game = game_directory()
    expected = json.loads((ROOT / 'research/evidence/game-layout-2026-12-12.json').read_text())
    identities = {row['path']: row['sha256'] for row in expected['data_files']}
    if sha(game / 'data.win') != identities['data.win']:
        raise ValueError('Unexpected native game input')
    original = next((p for p in (game / 'VM/backup.win', game / 'VM/data.win')
                     if p.is_file() and sha(p) == identities['VM/data.win']), None)
    if original is None:
        raise ValueError('Require matching original VM data or backup')
    live_hashes = {rel: sha(game / rel) for rel in identities}
    workspace = new_sandbox('vm-migration')
    sandbox = workspace.path
    config = next((p for p in (game / 'GMLoader/GMLoader.ini', game / 'VM/GMLoader.ini', game / 'GMLoader.ini') if p.is_file()), None)
    if config is None:
        raise ValueError('Require installed loader configuration and game support files')
    copy_file(config, sandbox / 'GMLoader.ini')
    prepare(game, args.package.resolve(), sandbox, original, seed_data=True)
    for path in args.loader_dir.resolve().iterdir():
        if path.name in ('GMLoader.ini', 'GMLoader.log', 'mods', 'GameSpecificData', 'data.win', 'backup.win'):
            continue
        target = sandbox / path.name
        if path.is_dir():
            copy_tree(path, target, dirs_exist_ok=True)
        else:
            copy_file(path, target)
    ini = sandbox / 'GMLoader.ini'
    base_config = re.sub(r'(?m)^SupportedDataHash=.*$', 'SupportedDataHash=10221212490675569913', ini.read_text())
    ini.write_text(base_config)
    report = {'sandbox': str(sandbox), 'loader_sha256': sha(sandbox / 'GMLoader.dll'),
              'entry_sha256': sha(sandbox / 'mods/csx/post/better_fonts.csx'),
              'vm_input_sha256': identities['VM/data.win'], 'game_launched': False, 'cases': []}
    for case in ('success', 'post-failure', 'after-failure', 'native-rejected'):
        for path in (sandbox / 'mods/csx/post/zz_failure.csx', sandbox / 'mods/csx/after/zz_failure.csx'):
            path.unlink(missing_ok=True)
        ini.write_text(base_config)
        if case == 'post-failure':
            (sandbox / 'mods/csx/post/zz_failure.csx').write_text('await Task.Delay(50); throw new Exception("intentional post failure");')
        if case == 'after-failure':
            copy_file(original, sandbox / 'data.win')
            (sandbox / 'mods/csx/after/zz_failure.csx').write_text('await Task.Delay(50); throw new Exception("intentional after failure");')
        if case == 'native-rejected':
            use_backup(sandbox, game / 'data.win')
            copy_file(game / 'data.win', sandbox / 'data.win')
            native_config = ini.read_text()
            ini.write_text(native_config.replace('10221212490675569913', '8261917225164384247'))
        before = sha(sandbox / 'data.win')
        print('Running ' + case, flush=True)
        process = subprocess.run([str(sandbox / 'GMLoader.exe')], cwd=ROOT,
                                 stdin=subprocess.DEVNULL, capture_output=True, text=True,
                                 encoding='utf-8', errors='replace', timeout=180)
        log = process.stdout + '\n' + process.stderr
        (args.output / (case + '.console.log')).write_text(log, encoding='utf-8')
        copy_file(sandbox / 'GMLoader.log', args.output / (case + '.loader.log'))
        after = sha(sandbox / 'data.win')
        if case == 'success':
            validate_log(log, process.returncode)
            check = subprocess.run(['pwsh', '-NoProfile', '-File', str(ROOT / 'tests/support/check_font_patch.ps1'),
                                    '-PatchedData', str(sandbox / 'data.win'), '-LibraryDirectory', str(sandbox)],
                                   capture_output=True, text=True, timeout=60)
            if check.returncode:
                raise RuntimeError(check.stdout + check.stderr)
            report['serialized_verification'] = json.loads(check.stdout)
            if args.keep_workspace:
                clean_data = (sandbox / 'data.win').read_bytes()
        else:
            if process.returncode == 0 or before != after:
                raise AssertionError(case + ': error status or preservation failed')
            if case == 'native-rejected' and 'YYC/AOT' not in log:
                raise AssertionError('Native rejection not explicit')
        report['cases'].append({'name': case, 'exit_code': process.returncode,
                                'before_sha256': before, 'after_sha256': after})
        (args.output / 'result.json').write_text(json.dumps(report, indent=2) + '\n')
    report['live_inputs_unchanged'] = all(sha(game / rel) == live_hashes[rel] for rel in live_hashes)
    (args.output / 'result.json').write_text(json.dumps(report, indent=2) + '\n')
    if args.keep_workspace:
        (sandbox / 'data.win').write_bytes(clean_data)
        ini.write_text(base_config)
        for phase in ('post', 'after'):
            (sandbox / 'mods/csx' / phase / 'zz_failure.csx').unlink(missing_ok=True)
        workspace.retain('Clean explicitly when the targeted diagnostics are complete')
    print(json.dumps(report))


if __name__ == '__main__':
    main()
