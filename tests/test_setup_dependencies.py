import re
import sys
import tomllib
from pathlib import Path
from unittest.mock import patch

import pytest
from packaging.markers import Marker
from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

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


@pytest.mark.parametrize(
    "lock_name, system, machine, version",
    [
        ("pylock.windows-amd64-py312.toml", "Windows", "AMD64", "3.12"),
        ("pylock.linux-x86_64-py311.toml", "Linux", "x86_64", "3.11"),
    ],
)
def test_native_runtime_locks_cover_project_dependencies(lock_name, system, machine, version):
    root = Path(setup_env.__file__).resolve().parent
    project = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    lock = tomllib.loads((root / "locks" / lock_name).read_text(encoding="utf-8"))
    environment = {
        "platform_system": system,
        "platform_machine": machine,
        "python_full_version": f"{version}.0",
        "python_version": version,
        "sys_platform": "win32" if system == "Windows" else "linux",
        "os_name": "nt" if system == "Windows" else "posix",
    }
    assert lock["requires-python"] == f"=={version}.*"
    marker = Marker(lock["environments"][0])
    assert marker.evaluate(environment)
    assert not marker.evaluate({**environment, "platform_system": "Darwin"})

    packages = {canonicalize_name(item["name"]): item for item in lock["packages"]}
    assert len(packages) == len(lock["packages"])
    assert canonicalize_name(project["name"]) not in packages
    for value in project["dependencies"]:
        requirement = Requirement(value)
        if requirement.marker is None or requirement.marker.evaluate(environment):
            assert packages[canonicalize_name(requirement.name)]["version"] in requirement.specifier

    for package in packages.values():
        artifacts = package.get("wheels", []) + ([package["sdist"]] if "sdist" in package else [])
        assert artifacts
        for artifact in artifacts:
            assert artifact["url"].startswith("https://files.pythonhosted.org/")
            assert re.fullmatch(r"[0-9a-f]{64}", artifact["hashes"]["sha256"])
