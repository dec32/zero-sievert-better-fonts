"""Release identity and orchestration, without GitHub writes or real game data."""
from datetime import date
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from tools import release
from tools.game.version import installed_version


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.game = self.root / 'game'
        self.document = self.game / 'Modding Documentation/Start.html'
        self.document.parent.mkdir(parents=True)
        self.document.write_text('<span class="version">Game 1.5.0 · Mod API 5</span>', encoding='utf-8')
        (self.root / 'release.toml').write_text('version = "1.0.0"\ngame_version = "1.5.0"\n')
        self.output = self.root / 'better-fonts'
        self.archive = self.output.with_suffix('.zip')
        self.events = []
        self.commit = 'a' * 40
        self.tag = 'v1.0.0-dev.20261212+zs1.5.0'
        self.dirty = self.remote_tag = ''
        self.addCleanup(patch.stopall)
        patch.object(release, 'ROOT', self.root).start()
        calendar = patch.object(release, 'date').start()
        calendar.today.return_value = date(2026, 12, 12)
        self.build = patch.object(release.build, 'build', side_effect=self.build_package).start()
        self.run = patch.object(release.subprocess, 'run', side_effect=self.command).start()

    def build_package(self, game, *, version):
        self.assertEqual(game, self.game)
        self.assertEqual(version, self.tag[1:])
        self.events.append('build')
        self.archive.write_bytes(b'new archive')
        return self.output

    def command(self, command, **kwargs):
        self.assertEqual(kwargs['cwd'], self.root)
        self.assertTrue(kwargs['check'])
        self.events.append(command)
        stdout = ''
        if command == ['git', 'rev-parse', 'HEAD']:
            stdout = self.commit + '\n'
        elif command[:3] == ['git', 'status', '--porcelain']:
            stdout = self.dirty
        elif command[:3] == ['git', 'ls-remote', '--tags']:
            stdout = self.remote_tag
        return subprocess.CompletedProcess(command, 0, stdout=stdout)

    def test_build_then_mark_latest_with_exact_commit_and_package_version(self):
        self.assertEqual(release.release(self.game), self.archive)
        command = self.events[-1]
        self.assertEqual(command[:5], ['gh', 'release', 'create', self.tag, str(self.archive)])
        self.assertEqual(command[command.index('--target') + 1], self.commit)
        self.assertEqual(command[command.index('--title') + 1], self.tag[1:])
        self.assertNotIn('--prerelease', command)
        self.assertNotIn('--latest=false', command)
        self.assertIn('--latest', command)
        self.assertEqual(self.events[-2], 'build')
        self.assertEqual(self.archive.read_bytes(), b'new archive')
        self.assertFalse(any('delete' in event or '-d' in event for event in self.events if isinstance(event, list)))

    def test_existing_tag_is_never_replaced(self):
        self.remote_tag = self.commit + '\trefs/tags/' + self.tag
        with self.assertRaisesRegex(ValueError, 'already exists'):
            release.release(self.game)
        self.build.assert_not_called()
        self.assertFalse(any(event[:3] == ['gh', 'release', 'create'] for event in self.events))

    def test_dirty_source_cannot_be_published_under_clean_commit_tag(self):
        self.dirty = ' M src/runtime.gml\n'
        with self.assertRaisesRegex(ValueError, 'Commit the intended changes'):
            release.release(self.game)
        self.build.assert_not_called()
        self.assertFalse(any(event[0] == 'gh' for event in self.events))

    def test_dry_run_allows_work_in_progress_and_never_builds_or_contacts_remote(self):
        self.dirty = '?? new-source.py\n'
        release.release(self.game, dry_run=True)
        self.assertEqual(self.events, [['git', 'rev-parse', 'HEAD']])
        self.build.assert_not_called()

    def test_game_version_mismatch_stops_before_build_or_git(self):
        self.document.write_text('<span class="version">Game 1.5.1 · Mod API 5</span>')
        with self.assertRaisesRegex(ValueError, 'differs from release.toml'):
            release.release(self.game)
        self.build.assert_not_called()
        self.run.assert_not_called()

    def test_missing_old_document_label_uses_explicit_configured_target(self):
        self.document.write_text('<html>Historical modding docs</html>')
        self.assertIsNone(installed_version(self.game))
        release.release(self.game, dry_run=True)
        self.build.assert_not_called()

    def test_build_failure_leaves_release_uncreated(self):
        self.build.side_effect = ValueError('build failed')
        with self.assertRaisesRegex(ValueError, 'build failed'):
            release.release(self.game)
        self.assertFalse(any(event[:3] == ['gh', 'release', 'create'] for event in self.events))

    def test_missing_archive_leaves_release_uncreated(self):
        self.build.side_effect = None
        self.build.return_value = self.output
        with self.assertRaisesRegex(ValueError, 'archive is missing'):
            release.release(self.game)
        self.assertFalse(any(event[:3] == ['gh', 'release', 'create'] for event in self.events))

    def test_upload_failure_is_reported(self):
        def fail_create(command, **kwargs):
            if command[:3] == ['gh', 'release', 'create']:
                raise subprocess.CalledProcessError(1, command)
            return self.command(command, **kwargs)
        self.run.side_effect = fail_create
        with self.assertRaises(subprocess.CalledProcessError):
            release.release(self.game)

    def test_unsupported_target_does_not_build_or_publish(self):
        with self.assertRaisesRegex(ValueError, 'Unknown release target'):
            release.release(self.game, 'steam')
        self.build.assert_not_called()
        self.run.assert_not_called()

    def test_version_format_and_calendar_date(self):
        self.assertEqual(release.release_version('1.0.0', '1.5.0', date(2026, 1, 2)),
                         '1.0.0-dev.20260102+zs1.5.0')
        for invalid in ('v1.0.0', '01.0.0', '1.0', '1.0.0-dev', 123):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                release.release_version(invalid, '1.5.0')

    def test_vm_uses_its_own_document_then_parent_if_absent(self):
        vm = self.game / 'VM'
        vm.mkdir()
        self.assertEqual(installed_version(vm), '1.5.0')
        vm_document = vm / 'Modding Documentation/Start.html'
        vm_document.parent.mkdir()
        vm_document.write_text('<span class="version">Game 1.4.13 · Mod API 3</span>')
        self.assertEqual(installed_version(vm), '1.4.13')

    def test_ambiguous_or_unsupported_document_label_is_rejected(self):
        for label in ('Game 1.5.0-beta · Mod API 5', 'Game 1.5.0</span><span class="version">Game 1.5.1'):
            with self.subTest(label=label):
                self.document.write_text('<span class="version">' + label + '</span>')
                with self.assertRaises(ValueError):
                    installed_version(self.game)
