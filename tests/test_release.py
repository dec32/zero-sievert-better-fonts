"""Release orchestration without network access or real game data."""
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools import release


class ReleaseTests(unittest.TestCase):
    def test_build_before_replacing_nightly_and_upload_new_archive(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / 'better-fonts'
            archive = output.with_suffix('.zip')
            events = []

            def build(game):
                events.append('build')
                archive.write_bytes(b'new archive')
                return output

            def run(command, **kwargs):
                events.append(command)
                self.assertEqual(kwargs['cwd'], release.ROOT)
                if command[:3] == ['gh', 'release', 'create']:
                    self.assertEqual(Path(command[4]).read_bytes(), b'new archive')
                    self.assertTrue(kwargs['check'])
                return subprocess.CompletedProcess(command, 0)

            with patch.object(release.build, 'build', side_effect=build), \
                 patch.object(release.subprocess, 'run', side_effect=run):
                self.assertEqual(release.release(Path(directory)), archive)
            self.assertEqual(events[1], 'build')
            self.assertEqual(events[2], ['gh', 'release', 'delete', 'nightly', '--yes'])
            self.assertEqual(events[3], ['git', 'tag', '-d', 'nightly'])
            self.assertEqual(events[4], ['git', 'push', '--delete', 'origin', 'nightly'])
            self.assertEqual(events[5][:4], ['gh', 'release', 'create', 'nightly'])

    def test_build_failure_leaves_remote_untouched(self):
        with patch.object(release.build, 'build', side_effect=ValueError('build failed')), \
             patch.object(release.subprocess, 'run') as run:
            with self.assertRaisesRegex(ValueError, 'build failed'):
                release.release(Path('game'))
            run.assert_called_once_with(['gh', 'auth', 'status'], cwd=release.ROOT, check=True)

    def test_missing_archive_leaves_remote_untouched(self):
        with tempfile.TemporaryDirectory() as directory, \
             patch.object(release.build, 'build', return_value=Path(directory) / 'missing'), \
             patch.object(release.subprocess, 'run') as run:
            with self.assertRaisesRegex(ValueError, 'archive is missing'):
                release.release(Path('game'))
            self.assertEqual(run.call_count, 1)

    def test_unsupported_target_does_not_build_or_publish(self):
        with patch.object(release.build, 'build') as build, \
             patch.object(release.subprocess, 'run') as run:
            with self.assertRaisesRegex(ValueError, 'Unknown release target'):
                release.release(Path('game'), 'steam')
            build.assert_not_called()
            run.assert_not_called()

    def test_upload_failure_is_reported(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / 'better-fonts'
            output.with_suffix('.zip').write_bytes(b'archive')

            def run(command, **kwargs):
                if command[:3] == ['gh', 'release', 'create']:
                    raise subprocess.CalledProcessError(1, command)
                return subprocess.CompletedProcess(command, 1)

            with patch.object(release.build, 'build', return_value=output), \
                 patch.object(release.subprocess, 'run', side_effect=run):
                with self.assertRaises(subprocess.CalledProcessError):
                    release.release(Path('game'))
