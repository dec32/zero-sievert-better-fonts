"""Run the prepared VM acceptance copy after closing the normal game.

Usage: .venv/Scripts/python.exe research/tools/run_vm_font_acceptance.py
Never deploys probe data. Copies the last Steam user's profile into the probe's
private DB root, disables platform writes through the prepared instrumentation,
and restores all player-file bytes. Keep the backup if recovery fails.
"""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from workspace import output_path, experiment, consume, snapshot_player, copy_file, copy_tree, hashes

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from tools.game.paths import game_directory
from loader_sandbox import copy_runtime


@experiment
def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prepared', type=Path, default=ROOT / 'research/.cache/patch-upgrade/acceptance-prepared.json')
    parser.add_argument('--output', type=Path, default=ROOT / 'research/.cache/patch-upgrade/runtime')
    args = parser.parse_args()
    prepared = json.loads(args.prepared.read_text())
    sandbox = Path(prepared['sandbox']).resolve()
    workspace = consume(sandbox)
    active = subprocess.run(['pwsh', '-NoProfile', '-Command',
                             "@(Get-Process 'ZERO Sievert' -ErrorAction SilentlyContinue).Count"],
                            capture_output=True, text=True, check=True)
    if active.stdout.strip() != '0':
        raise RuntimeError('Close the game first')
    prefix = prepared['profile_prefix'].rstrip('/')
    import re
    if not re.fullmatch('bf_font_accept_[a-f0-9]{8}', prefix):
        raise ValueError('Invalid isolated profile prefix')
    player = Path(os.environ['LOCALAPPDATA']) / 'ZERO_Sievert'
    if (player / prefix).exists():
        raise ValueError('Acceptance profile already exists; prepare a fresh sandbox')
    source = player / (player / 'last_steam_user.txt').read_text().strip()
    if source.parent != player or not source.is_dir():
        raise ValueError('Invalid original profile')
    output = output_path(args.output)
    output.mkdir(parents=True, exist_ok=True)
    print('Copying VM runtime resources', flush=True)
    copy_runtime(game_directory() / 'VM', sandbox)
    state = snapshot_player(player)
    before, backup = state.before, state.backup
    if hashes(backup) != before:
        raise RuntimeError('Player backup mismatch; game was not launched')
    report = {'sandbox': str(sandbox), 'player_backup': str(backup), 'runtime': None}
    process = None
    try:
        copy_tree(source, player / prefix)
        for name in ('bf-probe-crash.json', 'bf-probe-crash.txt', 'better-fonts-runtime.log'):
            (player / name).unlink(missing_ok=True)
        env = os.environ.copy()
        env.update(SteamAppId='1782120', SteamGameId='1782120')
        startup = subprocess.STARTUPINFO()
        startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        startup.wShowWindow = 0
        with (output / 'runner.log').open('wb') as log:
            process = subprocess.Popen([str(sandbox / 'ZERO Sievert.exe')], cwd=sandbox,
                                       env=env, startupinfo=startup, stdout=log, stderr=subprocess.STDOUT)
            report['pid'] = process.pid
            print('Started isolated VM PID ' + str(process.pid), flush=True)
            deadline = time.monotonic() + 100
            while process.poll() is None and time.monotonic() < deadline:
                if (player / 'bf-probe-crash.json').exists():
                    break
                time.sleep(.2)
            if process.poll() is None:
                process.kill()
                process.wait()
            report['exit_code'] = process.returncode
        result = player / prefix / 'font-acceptance.json'
        if result.is_file():
            report['runtime'] = json.loads(result.read_text(encoding='utf-8-sig'))
        crash = player / 'bf-probe-crash.json'
        if crash.exists():
            report['crash'] = json.loads(crash.read_text(encoding='utf-8-sig'))
        report['passed'] = process.returncode == 0 and bool(report['runtime'] and report['runtime'].get('passed')) and not crash.exists()
    finally:
        if process and process.poll() is None:
            process.kill()
            process.wait()
        for parent in (player, player / prefix):
            for file in parent.glob('*'):
                if file.is_file() and (file.name.startswith(('font-', 'bf-probe-', 'better-fonts-runtime'))):
                    copy_file(file, output / file.name)
        current = hashes(player)
        report['original_save_bytes_unchanged_before_restore'] = all(
            current.get(name) == digest for name, digest in before.items() if name.startswith(source.name + '/') and name.endswith('.dat'))
        state.restore()
        report['player_files_restored'] = hashes(player) == before
        # Only remove empty directories under the newly created private profile.
        profile = (player / prefix).resolve()
        if profile.parent != player.resolve():
            raise ValueError('Profile cleanup escaped player directory')
        for directory in sorted((p for p in profile.rglob('*') if p.is_dir()), key=lambda p: len(p.parts), reverse=True):
            directory.rmdir()
        if profile.exists():
            profile.rmdir()
        (output / 'result.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report))
    if not report.get('passed') or not report['player_files_restored']:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
