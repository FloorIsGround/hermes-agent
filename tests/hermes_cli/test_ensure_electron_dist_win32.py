"""Tests for ``ensure-electron-dist-win32.cjs`` prebuilder script.

The script creates a Windows directory junction from the root-level
``node_modules/electron/dist`` to the app-local
``apps/desktop/node_modules/electron/dist`` when npm workspaces hoisted
electron to the app directory instead of the root.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

import pytest


@pytest.fixture
def desktop_tree(tmp_path: Path) -> tuple[Path, Path]:
    """Create a minimal monorepo tree with desktop app directory."""
    root = tmp_path / "hermes-agent"
    desktop_dir = root / "apps" / "desktop"
    desktop_dir.mkdir(parents=True)
    return root, desktop_dir


def _run_script(desktop_dir: Path) -> subprocess.CompletedProcess:
    """Run the ensure-electron-dist-win32.cjs script."""
    script = desktop_dir / "scripts" / "ensure-electron-dist-win32.cjs"
    return subprocess.run(
        ["node", str(script)],
        capture_output=True,
        text=True,
        cwd=desktop_dir,
    )


@pytest.mark.skipif(sys.platform != "win32", reason="Windows-only junction test")
class TestEnsureElectronDistWin32:
    """Tests for the Windows electron dist junction creation script."""

    def test_noop_when_root_has_binary(self, desktop_tree: tuple[Path, Path]):
        """When root node_modules/electron/dist/electron.exe exists, no-op."""
        root, desktop_dir = desktop_tree
        # Create root electron dist with binary
        root_dist = root / "node_modules" / "electron" / "dist"
        root_dist.mkdir(parents=True)
        (root_dist / "electron.exe").write_text("", encoding="utf-8")

        # Create app-local electron dist with binary
        app_dist = desktop_dir / "node_modules" / "electron" / "dist"
        app_dist.mkdir(parents=True)
        (app_dist / "electron.exe").write_text("", encoding="utf-8")

        result = _run_script(desktop_dir)
        assert result.returncode == 0
        # No junction should be created (root already has binary)
        assert not (root / "node_modules" / "electron").is_symlink()

    def test_creates_junction_when_app_has_binary(self, desktop_tree: tuple[Path, Path]):
        """When app-local has binary but root doesn't, create junction."""
        root, desktop_dir = desktop_tree
        # Create app-local electron dist with binary
        app_dist = desktop_dir / "node_modules" / "electron" / "dist"
        app_dist.mkdir(parents=True)
        (app_dist / "electron.exe").write_text("", encoding="utf-8")

        result = _run_script(desktop_dir)
        assert result.returncode == 0
        # Junction should be created
        root_electron = root / "node_modules" / "electron"
        assert root_electron.exists()
        # Verify it's a junction/directory that resolves to the app-local path
        # On Windows, junctions appear as directories
        assert (root_electron / "dist" / "electron.exe").exists()

    def test_noop_when_neither_has_binary(self, desktop_tree: tuple[Path, Path]):
        """When neither root nor app-local has binary, no-op."""
        root, desktop_dir = desktop_tree
        # Create empty electron directories
        (root / "node_modules" / "electron" / "dist").mkdir(parents=True)
        (desktop_dir / "node_modules" / "electron" / "dist").mkdir(parents=True)

        result = _run_script(desktop_dir)
        assert result.returncode == 0
        # No junction should be created
        assert not (root / "node_modules" / "electron").is_symlink()

    def test_removes_stale_dir_before_creating_junction(
        self, desktop_tree: tuple[Path, Path]
    ):
        """When root has an empty/stale electron dir, remove it and create junction."""
        root, desktop_dir = desktop_tree
        # Create stale root electron dir (no binary)
        root_electron = root / "node_modules" / "electron"
        root_electron.mkdir(parents=True)
        (root_electron / "dist").mkdir()
        # Create app-local electron dist with binary
        app_dist = desktop_dir / "node_modules" / "electron" / "dist"
        app_dist.mkdir(parents=True)
        (app_dist / "electron.exe").write_text("", encoding="utf-8")

        result = _run_script(desktop_dir)
        assert result.returncode == 0
        # Junction should be created
        assert (root_electron / "dist" / "electron.exe").exists()

    def test_preserves_existing_junction_pointing_to_correct_target(
        self, desktop_tree: tuple[Path, Path]
    ):
        """When junction already exists and points to correct target, no-op."""
        root, desktop_dir = desktop_tree
        # Create app-local electron dist with binary
        app_dist = desktop_dir / "node_modules" / "electron" / "dist"
        app_dist.mkdir(parents=True)
        (app_dist / "electron.exe").write_text("", encoding="utf-8")

        # Create junction (first run)
        _run_script(desktop_dir)

        # Run again - should be no-op
        result = _run_script(desktop_dir)
        assert result.returncode == 0
        # Junction should still work
        assert (root / "node_modules" / "electron" / "dist" / "electron.exe").exists()


@pytest.mark.skipif(sys.platform == "win32", reason="Non-Windows test")
class TestEnsureElectronDistNonWindows:
    """Tests for non-Windows platforms (should be no-op)."""

    def test_exits_early_on_non_windows(self, desktop_tree: tuple[Path, Path]):
        """Script should exit immediately on non-Windows platforms."""
        root, desktop_dir = desktop_tree
        # Create app-local electron dist with binary
        app_dist = desktop_dir / "node_modules" / "electron" / "dist"
        app_dist.mkdir(parents=True)
        (app_dist / "electron").write_text("", encoding="utf-8")

        result = _run_script(desktop_dir)
        assert result.returncode == 0
        # No junction should be created
        assert not (root / "node_modules" / "electron").exists()
