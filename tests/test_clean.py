"""Cache cleanup stays inside fixed roots and refuses protected research state."""
import json
from pathlib import Path
import tempfile
import unittest

from tools.clean import clean


class CleanTests(unittest.TestCase):
    def setUp(self):
        parent = Path(__file__).resolve().parents[1] / '.cache/clean-tests'
        parent.mkdir(parents=True, exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(dir=parent)
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        for name in ['.cache/font.bin', 'research/.cache/study/font.bin',
                     '.venv/keep', 'research/.venv/keep', 'dist/keep', 'research/evidence/keep']:
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b'fixture')

    def test_only_the_two_cache_roots_are_removed(self):
        clean(self.root)
        self.assertFalse((self.root / '.cache').exists())
        self.assertFalse((self.root / 'research/.cache').exists())
        for name in ['.venv/keep', 'research/.venv/keep', 'dist/keep', 'research/evidence/keep']:
            self.assertEqual((self.root / name).read_bytes(), b'fixture')
        clean(self.root)  # Already-clean repositories are valid.

    def test_preview_leaves_both_caches_intact(self):
        clean(self.root, dry_run=True)
        self.assertTrue((self.root / '.cache/font.bin').exists())
        self.assertTrue((self.root / 'research/.cache/study/font.bin').exists())

    def test_recovery_or_active_state_blocks_all_deletion(self):
        marker = self.root / 'research/.cache/runs/player/.research-workspace.json'
        marker.parent.mkdir(parents=True)
        for state in ['active', 'recovery', 'unknown']:
            marker.write_text(json.dumps({'owner': 'better-fonts-research-v1', 'state': state}))
            with self.subTest(state=state), self.assertRaises(ValueError):
                clean(self.root)
            self.assertTrue((self.root / '.cache/font.bin').exists())

    def test_lock_blocks_all_deletion(self):
        (self.root / 'research/.cache/player-state.lock').write_text('123')
        with self.assertRaisesRegex(ValueError, 'locked'):
            clean(self.root)
        self.assertTrue((self.root / '.cache/font.bin').exists())

    def test_link_cannot_redirect_cleanup_to_other_files(self):
        link = self.root / '.cache/external'
        try:
            link.symlink_to(self.root / 'dist', target_is_directory=True)
        except OSError:
            self.skipTest('Symlink creation unavailable')
        try:
            with self.assertRaisesRegex(ValueError, 'link'):
                clean(self.root)
            self.assertTrue((self.root / 'dist/keep').exists())
        finally:
            link.unlink()
