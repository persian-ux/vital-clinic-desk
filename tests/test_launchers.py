"""Regression checks for incomplete extraction and shell-free Node launchers."""
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from scripts import bootstrap, node_tools


class LauncherTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="Vital HS TRADER ")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def make_frontend(self):
        frontend = self.root / "frontend"
        for name in ("package.json", "package-lock.json", ".env.example", "app/layout.jsx", "components/ClinicApp.jsx"):
            p = frontend / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text("{}")
        return frontend

    def test_missing_frontend_stops_before_install_and_keeps_settings(self):
        env = self.root / ".env"
        env.write_text("DO_NOT_REPLACE=existing-local-configuration\n")
        with patch.object(bootstrap, "ROOT", self.root), patch.object(bootstrap, "npm_command") as npm, patch.object(bootstrap.venv, "EnvBuilder") as venv:
            with self.assertRaisesRegex(node_tools.SetupError, "incompletely extracted"):
                bootstrap.main()
        npm.assert_not_called()
        venv.assert_not_called()
        self.assertEqual(env.read_text(), "DO_NOT_REPLACE=existing-local-configuration\n")

    def test_frontend_file_instead_of_directory_is_diagnosed(self):
        (self.root / "frontend").write_text("not a directory")
        with self.assertRaisesRegex(node_tools.SetupError, "frontend"):
            node_tools.require_frontend(self.root)

    def test_partial_extraction_names_missing_lockfile(self):
        frontend = self.make_frontend()
        (frontend / "package-lock.json").unlink()
        with self.assertRaisesRegex(node_tools.SetupError, "package-lock.json"):
            node_tools.require_frontend(self.root)

    def test_complete_frontend_under_path_with_spaces_is_accepted(self):
        frontend = self.make_frontend()
        self.assertEqual(node_tools.require_frontend(self.root), frontend)

    def test_windows_npm_layout_keeps_paths_and_arguments_separate(self):
        node = self.root / "Program Files & Tools" / "node.exe"
        node.parent.mkdir()
        node.touch()
        cli = node.parent / "node_modules/npm/bin/npm-cli.js"
        cli.parent.mkdir(parents=True)
        cli.touch()
        with patch.object(node_tools, "node_executable", return_value=str(node)), patch.object(node_tools.shutil, "which", return_value=None):
            self.assertEqual(node_tools.npm_command("ci"), [str(node), str(cli), "ci"])

    def test_missing_npm_gives_actionable_error(self):
        node = self.root / "node.exe"
        node.touch()
        with patch.object(node_tools, "node_executable", return_value=str(node)), patch.object(node_tools.shutil, "which", return_value=None):
            with self.assertRaisesRegex(node_tools.SetupError, "npm included"):
                node_tools.npm_command("ci")

    def test_unsupported_node_is_rejected(self):
        result = subprocess.CompletedProcess([], 0, stdout=json.dumps({"path": str(self.root / "node.exe"), "version": "20.0.0"}))
        with patch.object(node_tools.shutil, "which", return_value="node"), patch.object(node_tools.subprocess, "run", return_value=result):
            with self.assertRaisesRegex(node_tools.SetupError, "22 or newer"):
                node_tools.node_executable()

    def test_next_dependency_is_checked_before_start(self):
        frontend = self.make_frontend()
        with self.assertRaisesRegex(node_tools.SetupError, "setup_local.cmd"):
            node_tools.next_command(frontend, "dev")


if __name__ == "__main__":
    unittest.main()
