"""Probe Aurie/YYToolkit initialization on a managed native game copy.

Requires pinned framework binaries, SDK and built module under
research/.cache/aot-research (see migration documentation). Never patches the
installed executable. Backs up and restores all player files around launch.
"""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import argparse
import time

from workspace import experiment, sandbox as new_sandbox, consume, snapshot_player, copy_file, copy_tree, hashes

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from tools.game.paths import game_directory


@experiment
def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reuse-sandbox', type=Path)
    parser.add_argument('--keep-workspace', action='store_true', help='Retain explicitly for --reuse-sandbox; clean when the comparison is complete')
    args = parser.parse_args()
    cache = ROOT / 'research/.cache/aot-research'
    output = ROOT / 'research/.cache/aot-extension'
    output.mkdir(parents=True, exist_ok=True)
    game = game_directory()
    active = subprocess.run(['powershell', '-NoProfile', '-Command',
                             "@(Get-Process -Name 'ZERO Sievert' -ErrorAction SilentlyContinue).Count"],
                            capture_output=True, text=True, check=True)
    if active.stdout.strip() != '0':
        raise RuntimeError('Close the game before the player-state-preserving probe')
    workspace = consume(args.reuse_sandbox) if args.reuse_sandbox else new_sandbox('aot-bootstrap')
    isolated = workspace.path
    print('Preparing native copy at ' + str(isolated), flush=True)
    if not args.reuse_sandbox:
        for path in game.iterdir():
            if path.is_file() and not path.name.startswith('GMLoader') and path.name != 'backup.win':
                copy_file(path, isolated / path.name)
        for name in ('ZS_vanilla', 'DLC'):
            copy_tree(game / name, isolated / name)
    for name in ('Native', 'Aurie'):
        (isolated / 'mods' / name).mkdir(parents=True, exist_ok=True)
    copy_file(cache / 'bin/AurieCore.dll', isolated / 'mods/Native/AurieCore.dll')
    (isolated / 'mods/Aurie/YYToolkit.dll').unlink(missing_ok=True)
    copy_file(cache / 'build-v5/Release/BetterFontsExtensionProbe.dll',
              isolated / 'mods/Aurie/BetterFontsExtensionProbe.dll')
    original_exe_sha = hashlib.sha256((game / 'ZERO Sievert.exe').read_bytes()).hexdigest()
    if not args.reuse_sandbox:
        patch = subprocess.run([str(cache / 'bin/AuriePatcher.exe'), str(isolated / 'ZERO Sievert.exe'),
                                str(isolated / 'mods/Native/AurieCore.dll'), 'install'],
                               capture_output=True, text=True, timeout=30)
        (output / 'patcher.log').write_text(patch.stdout + patch.stderr, encoding='utf-8')
        if patch.returncode: raise RuntimeError('AuriePatcher failed; see patcher.log')
    for path in isolated.rglob('*.log'):
        path.unlink()
    player = Path(os.environ['LOCALAPPDATA']) / 'ZERO_Sievert'
    state = snapshot_player(player)
    before, backup = state.before, state.backup
    report = {'sandbox': str(isolated), 'player_backup': str(backup),
              'native_executable_sha256': original_exe_sha,
              'before_player_file_count': len(before), 'font_modification': False,
              'entry_point': 'Steamworks extension initialization', 'observed_processes': []}
    executable = str(isolated / 'ZERO Sievert.exe')
    def sandbox_processes():
        escaped = executable.replace("'", "''")
        command = ("@(Get-CimInstance Win32_Process -Filter \"Name = 'ZERO Sievert.exe'\" | "
                   "Where-Object ExecutablePath -eq '" + escaped + "' | Select-Object -ExpandProperty ProcessId) | ConvertTo-Json -Compress")
        found = subprocess.run(['powershell', '-NoProfile', '-Command', command], capture_output=True, text=True, check=True)
        value = json.loads(found.stdout) if found.stdout.strip() else []
        return value if isinstance(value, list) else [value]
    process = None
    try:
        env = os.environ.copy()
        env.update(SteamAppId='1782120', SteamGameId='1782120')
        startup = subprocess.STARTUPINFO()
        startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        startup.wShowWindow = 0
        with (output / 'runner.log').open('wb') as console:
            process = subprocess.Popen([str(isolated / 'ZERO Sievert.exe')], cwd=isolated,
                                       env=env, startupinfo=startup, stdout=console, stderr=subprocess.STDOUT)
            print('Started native bootstrap, PID ' + str(process.pid), flush=True)
            report['pid'] = process.pid
            deadline = time.monotonic() + 80
            while time.monotonic() < deadline:
                live = sandbox_processes()
                report['observed_processes'] = sorted(set(report['observed_processes'] + live))
                marker = isolated / 'bf-aot-probe.log'
                if marker.exists() and 'late_resolution_complete' in marker.read_text():
                    break
                if not live and process.poll() is not None:
                    break
                time.sleep(0.5)
            else:
                raise TimeoutError('Native bootstrap did not complete within 80 seconds')
            report['exit_code'] = process.poll()
    except Exception as error:
        report['error'] = str(error)
    finally:
        if process is not None and process.poll() is None:
            process.kill()
            process.wait()
        for pid in sandbox_processes():
            subprocess.run(['powershell', '-NoProfile', '-Command', f'Stop-Process -Id {int(pid)} -Force -ErrorAction SilentlyContinue'], check=True)
        for path in isolated.rglob('*.log'):
            relative = path.relative_to(isolated)
            destination = output / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            copy_file(path, destination)
        log = isolated / 'bf-aot-probe.log'
        report['probe_log'] = log.read_text(encoding='utf-8') if log.exists() else None
        report['interface_ready'] = bool(report['probe_log'] and 'interface_ready' in report['probe_log'])
        report['frame_callback_reached'] = bool(report['probe_log'] and 'frame_callback_reached' in report['probe_log'])
        report['runner_interface_captured'] = bool(report['probe_log'] and 'runner_interface_captured' in report['probe_log'])
        state.restore()
        report['player_files_restored'] = hashes(player) == before
        report['installed_executable_unchanged'] = hashlib.sha256((game / 'ZERO Sievert.exe').read_bytes()).hexdigest() == original_exe_sha
        (output / 'result.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    if args.keep_workspace and report['player_files_restored'] and 'error' not in report:
        workspace.retain('Reuse with --reuse-sandbox, or clean when the comparison is complete')
    print(json.dumps(report))


if __name__ == '__main__':
    main()
