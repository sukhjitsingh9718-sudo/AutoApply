import sys
from pathlib import Path
from unittest.mock import patch

import setup_env


def test_requirements_delegates_to_project_metadata():
    project_root = Path(setup_env.__file__).resolve().parent
    requirements = (project_root / "requirements.txt").read_text(encoding="utf-8")
    install_entries = [line for line in requirements.splitlines() if line and not line.startswith("#")]
    assert install_entries == ["-e ."]


def test_setup_resolves_project_even_when_invoked_from_elsewhere(tmp_path, monkeypatch):
    project_root = Path(setup_env.__file__).resolve().parent
    monkeypatch.chdir(tmp_path)

    with patch("setup_env.subprocess.check_call") as install:
        setup_env.install_requirements()

    install.assert_called_once_with(
        [sys.executable, "-m", "pip", "install", "-r", str(project_root / "requirements.txt")],
        cwd=project_root,
    )
