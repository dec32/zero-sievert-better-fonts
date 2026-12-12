"""Exercise storage limits and recovery using tiny local fixtures, never game files."""
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "research/tools"))
import workspace as w
from loader_sandbox import use_backup


class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        parent = ROOT / "research/.cache/tests"
        parent.mkdir(parents=True, exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(dir=parent)
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.cache = self.root / "cache"
        self.runs = self.cache / "runs"
        self.cache.mkdir()
        for target, value in [("CACHE", self.cache), ("RUNS", self.runs)]:
            patcher = patch.object(w, target, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        patcher = patch.object(w, "require_closed_game")
        patcher.start()
        self.addCleanup(patcher.stop)
        patcher = patch.dict(os.environ, {"RESEARCH_MAX_RUN_BYTES": "4096",
                                         "RESEARCH_MAX_TOTAL_BYTES": "16384",
                                         "RESEARCH_MIN_FREE_BYTES": "1"})
        patcher.start()
        self.addCleanup(patcher.stop)
        self.player = self.root / "local/ZERO_Sievert"
        self.player.mkdir(parents=True)
        (self.player / "save.dat").write_bytes(b"original save")

    def test_success_and_failure_remove_large_fixture(self):
        for failure in [False, True]:
            paths = []
            @w.experiment
            def run():
                run = w.sandbox("fixture")
                paths.append(run.path)
                (run.path / "data.win").write_bytes(b"disposable")
                if failure:
                    raise RuntimeError("compile failed")
            if failure:
                with self.assertRaisesRegex(RuntimeError, "compile failed"):
                    run()
            else:
                run()
            self.assertFalse(paths[0].exists())

    def test_prepared_workspace_is_consumed_once(self):
        @w.experiment
        def prepare():
            run = w.sandbox("prepared")
            run.retain("Consume with runtime test or clean when abandoned")
            return run.path
        path = prepare()
        self.assertTrue(path.exists())
        @w.experiment
        def consume():
            w.consume(path)
            raise RuntimeError("runner failed")
        with self.assertRaises(RuntimeError):
            consume()
        self.assertFalse(path.exists())

    def test_retention_does_not_hide_an_interrupted_prepare(self):
        with self.assertRaises(KeyboardInterrupt):
            with w.Workspace("fixture") as run:
                run.retain("Prepare not yet completed")
                path = run.path
                raise KeyboardInterrupt()
        self.assertFalse(path.exists())

    def test_copy_budget_rejects_before_writing(self):
        source = self.root / "source"
        source.write_bytes(b"x" * 5000)
        with w.Workspace("fixture") as run:
            with self.assertRaisesRegex(OSError, "budget exceeded"):
                w.copy_file(source, run.path / "data.win")
            self.assertFalse((run.path / "data.win").exists())

    def test_total_budget_includes_retained_workspaces(self):
        with w.Workspace("first") as first:
            (first.path / "data.win").write_bytes(b"x" * 2000)
            first.retain("Manual cleanup after comparison")
        with patch.dict(os.environ, {"RESEARCH_MAX_TOTAL_BYTES": "2500"}):
            with w.Workspace("second") as second:
                with self.assertRaisesRegex(OSError, "total budget"):
                    w.check_space(second.path, 600)

    def test_low_disk_space_rejects_before_copy(self):
        with patch.object(w.shutil, "disk_usage", return_value=SimpleNamespace(free=10)):
            with self.assertRaisesRegex(OSError, "Insufficient disk space"):
                w.check_space(self.root, 10)

    def test_player_files_restore_on_failure_and_backup_is_removed(self):
        before = w.hashes(self.player)
        with self.assertRaisesRegex(RuntimeError, "runner failed"):
            with w.PlayerState(self.player) as state:
                backup = state.workspace.path
                (self.player / "save.dat").write_bytes(b"changed")
                (self.player / "new.log").write_text("new")
                raise RuntimeError("runner failed")
        self.assertEqual(w.hashes(self.player), before)
        self.assertFalse(backup.exists())
        self.assertFalse((self.cache / "player-state.lock").exists())

    def test_failed_recovery_preserves_backup_and_blocks_clean(self):
        state = w.PlayerState(self.player)
        state.__enter__()
        with patch.object(w, "copy_tree", side_effect=OSError("restore failed")):
            with self.assertRaisesRegex(OSError, "restore failed"):
                state.__exit__(None, None, None)
        self.assertTrue((state.backup / "save.dat").exists())
        self.assertEqual(w.owned(state.workspace.path)[1]["state"], "recovery")
        with self.assertRaisesRegex(ValueError, "recovery"):
            w.clean(state.workspace.path)
        with self.assertRaisesRegex(RuntimeError, "existing player recovery"):
            with w.PlayerState(self.player):
                self.fail("An unresolved recovery must block new player experiments")

    def test_backup_capture_failure_releases_lock_and_cleans_partial_copy(self):
        with patch.object(w, "copy_tree", side_effect=OSError("copy failed")):
            with self.assertRaises(OSError):
                with w.PlayerState(self.player):
                    self.fail("Capture should fail")
        self.assertFalse((self.cache / "player-state.lock").exists())
        self.assertEqual(list(self.runs.iterdir()), [])

    def test_two_player_sessions_cannot_overlap(self):
        with w.PlayerState(self.player):
            with self.assertRaisesRegex(RuntimeError, "locked"):
                with w.PlayerState(self.player):
                    self.fail("Player lock was ignored")

    def test_close_is_idempotent_for_case_loops(self):
        @w.experiment
        def run():
            for _ in range(2):
                state = w.snapshot_player(self.player)
                state.close()
                state.close()
                fixture = w.sandbox("fixture")
                fixture.close()
        run()
        self.assertEqual(list(self.runs.iterdir()), [])

    def test_clean_refuses_unowned_and_active_directories(self):
        with self.assertRaises(ValueError):
            w.clean(self.player)
        with w.Workspace("fixture") as run:
            with self.assertRaises(ValueError):
                w.clean(run.path)

    def test_recover_after_interruption_restores_before_deleting(self):
        state = w.PlayerState(self.player)
        state.__enter__()
        (self.player / "save.dat").write_bytes(b"changed")
        # Emulate process termination without context-manager cleanup.
        state.workspace.lease.__exit__(None, None, None)
        state.lease.__exit__(None, None, None)
        with patch.object(w, "pid_alive", return_value=False), \
             patch.object(w.subprocess, "run", return_value=SimpleNamespace(stdout="0")), \
             patch.dict(os.environ, {"LOCALAPPDATA": str(self.player.parent)}):
            w.recover(state.workspace.path)
        self.assertEqual((self.player / "save.dat").read_bytes(), b"original save")
        self.assertFalse(state.workspace.path.exists())

    def test_existing_gmloader_backup_is_referenced_without_copy(self):
        original = self.root / "backup.win"
        original.write_bytes(b"original game")
        @w.experiment
        def prepare():
            run = w.sandbox("fixture")
            ini = run.path / "GMLoader.ini"
            ini.write_text("BackupData=backup.win\nAutoDeleteBackup=true\nAutoGameStart=true\nCheckHash=false\n")
            use_backup(run.path, original)
            config = ini.read_text()
            self.assertIn("BackupData=" + original.resolve().as_posix(), config)
            self.assertIn("AutoDeleteBackup=false", config)
            self.assertFalse((run.path / "backup.win").exists())
        prepare()
        self.assertEqual(original.read_bytes(), b"original game")

    def test_loader_preparation_creates_no_duplicate_original(self):
        from loader_sandbox import prepare
        from tools.deployment import installation_paths
        game, package = self.root / "game", self.root / "package"
        settings = {
            "AutoGameStart": "true", "AutoDeleteBackup": "true", "CheckHash": "true",
            "ConvertMode": "false", "ProcessIsolatedMods": "false",
            "GameExecutable": "ZERO Sievert.exe", "GameData": "data.win", "BackupData": "backup.win",
            "ModsDirectory": "mods", "ImportPreCSX": "mods/csx/pre",
            "ImportBuiltinCSX": "mods/csx/builtin", "ImportPostCSX": "mods/csx/post",
            "ImportAfterCSX": "mods/csx/after",
        }
        files = {"GMLoader.ini": "\n".join(f"{k}={v}" for k, v in settings.items()),
                 "GMLoader.exe": "loader", "GameSpecificData/fixture.json": "{}",
                 "mods/csx/builtin/fixture.csx": "builtin", "backup.win": "original data"}
        for relative, content in files.items():
            path = game / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content)
        entry = package / "mods/csx/post/better_fonts.csx"
        entry.parent.mkdir(parents=True)
        entry.write_text("package")
        @w.experiment
        def prepare_fixture():
            run = w.sandbox("loader-fixture")
            with patch("loader_sandbox.mod_installation_paths", return_value=installation_paths(game)):
                prepare(game, package, run.path, game / "backup.win", loader=game)
            self.assertTrue((run.path / "mods/csx/post/better_fonts.csx").exists())
            self.assertFalse((run.path / "backup.win").exists())
            self.assertFalse((run.path / "data.win").exists())
            self.assertIn((game / "backup.win").resolve().as_posix(), (run.path / "GMLoader.ini").read_text())
        prepare_fixture()
        self.assertEqual((game / "backup.win").read_text(), "original data")

    def test_runtime_copy_preserves_loader_config_and_does_not_copy_backups(self):
        from loader_sandbox import copy_runtime
        source = self.root / "runtime"
        source.mkdir()
        for name in ["data.win", "backup.win", "GMLoader.ini", "UndertaleModLib.dll", "ZERO Sievert.exe"]:
            (source / name).write_text("installed " + name)
        with w.Workspace("runtime-fixture") as run:
            for name in ["data.win", "GMLoader.ini", "UndertaleModLib.dll"]:
                (run.path / name).write_text("isolated " + name)
            copy_runtime(source, run.path)
            for name in ["data.win", "GMLoader.ini", "UndertaleModLib.dll"]:
                self.assertEqual((run.path / name).read_text(), "isolated " + name)
            self.assertFalse((run.path / "backup.win").exists())
            self.assertTrue((run.path / "ZERO Sievert.exe").exists())

    def test_shared_input_change_is_detected_without_a_backup_copy(self):
        original = self.root / "backup.win"
        original.write_bytes(b"original")
        @w.experiment
        def mutate():
            w.protect_input(original)
            original.write_bytes(b"unexpected mutation")
        with self.assertRaisesRegex(RuntimeError, "Shared original changed"):
            mutate()

    def prepare_acceptance(self, fail=False):
        import prepare_vm_font_acceptance as driver
        loader = self.root / "loader"
        loader.mkdir()
        (loader / "backup.win").write_bytes(b"original")
        package = self.root / "package"
        for relative in ["mods/csx/post/better_fonts.csx", "mods/BetterFonts/runtime.gml"]:
            path = package / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("fixture")
        output = self.cache / "prepared.json"
        def prepare(game, package, sandbox, original, **kwargs):
            shutil.copytree(package / "mods", sandbox / "mods")
        def validate(log, code):
            if code:
                raise RuntimeError("compile failed")
        with patch.object(sys, "argv", ["prepare", "--package", str(package), "--output", str(output)]), \
             patch.object(driver, "game_directory", return_value=self.root), \
             patch.object(driver, "installation_game_directory", return_value=self.root), \
             patch.object(driver, "loader_directory", return_value=loader), \
             patch.object(driver, "loader_settings", return_value={}), \
             patch.object(driver.hashlib, "sha256", return_value=SimpleNamespace(hexdigest=lambda: "23b50da0f238c42267d3892ceac903e5ff5853bfb60f08609c558158049b5165")), \
             patch.object(driver, "prepare", side_effect=prepare), \
             patch.object(driver, "validate_log", side_effect=validate), \
             patch.object(driver.subprocess, "run", return_value=SimpleNamespace(returncode=int(fail), stdout="compile log", stderr="")):
            driver.main()
        return output

    def test_acceptance_prepare_retains_until_runner_consumes_it(self):
        output = self.prepare_acceptance()
        path = Path(json.loads(output.read_text())["sandbox"])
        self.assertEqual(w.owned(path)[1]["state"], "retained")
        @w.experiment
        def consume():
            w.consume(path)
        consume()
        self.assertFalse(path.exists())

    def test_failed_acceptance_compile_removes_fixture_and_keeps_log(self):
        with self.assertRaisesRegex(RuntimeError, "compile failed"):
            self.prepare_acceptance(fail=True)
        self.assertEqual(list(self.runs.iterdir()), [])
        self.assertEqual((self.cache / "prepared.log").read_text(), "compile log")

    def test_clean_refuses_a_nested_link_without_touching_target(self):
        with w.Workspace("fixture") as run:
            run.retain("Explicit link safety fixture")
        link = run.path / "linked-save"
        try:
            link.symlink_to(self.player, target_is_directory=True)
        except OSError:
            self.skipTest("Symlink creation is unavailable")
        try:
            with self.assertRaisesRegex(ValueError, "Linked"):
                w.clean(run.path)
        finally:
            link.unlink()
        w.clean(run.path)
        self.assertEqual((self.player / "save.dat").read_bytes(), b"original save")


if __name__ == "__main__":
    unittest.main()
