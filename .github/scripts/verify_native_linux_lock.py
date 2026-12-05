"""Verify native runtime lock artifacts independently against official PyPI metadata."""

import argparse
import concurrent.futures
import json
import platform
import re
import sys
import tomllib
from pathlib import Path
from urllib.request import urlopen

from pip._vendor.packaging.requirements import Requirement
from pip._vendor.packaging.specifiers import SpecifierSet
from pip._vendor.packaging.utils import canonicalize_name

LOCK_FILENAME = "pylock.linux-x86_64-py311.toml"


def verify_artifact(package):
    name, version = package["name"], package["version"]
    with urlopen(f"https://pypi.org/pypi/{name}/{version}/json", timeout=20) as response:
        release = json.load(response)
    assert release["info"]["version"] == version, name
    assert not [v for v in release["vulnerabilities"] if not v.get("withdrawn")], name
    files = {artifact["filename"]: artifact for artifact in release["urls"]}
    artifacts = package.get("wheels", []) + ([package["sdist"]] if "sdist" in package else [])
    assert len(artifacts) == 1, name
    locked = artifacts[0]
    actual = files[locked["name"]]
    assert actual["url"] == locked["url"] and locked["url"].startswith("https://files.pythonhosted.org/"), name
    assert not actual["yanked"], name
    digest = locked["hashes"]["sha256"]
    assert re.fullmatch(r"[a-f0-9]{64}", digest) and actual["digests"]["sha256"] == digest, name
    constraint = actual["requires_python"] or release["info"]["requires_python"] or ""
    assert SpecifierSet(constraint).contains(platform.python_version()), name
    return {"name": name, "version": version, "filename": locked["name"], "sha256": digest}


def verify_lock(work, output):
    assert sys.version_info[:2] == (3, 11)
    assert platform.system() == "Linux" and platform.machine() == "x86_64"
    raw = (work / "pylock.toml").read_text(encoding="utf-8")
    document = tomllib.loads(raw)
    packages = document["packages"]
    versions = {canonicalize_name(package["name"]): package["version"] for package in packages}
    assert len(versions) == len(packages), "duplicate package"
    project = tomllib.loads(Path("pyproject.toml").read_text(encoding="utf-8"))["project"]
    assert canonicalize_name(project["name"]) not in versions, "local source path leaked into runtime lock"
    for definition in project["dependencies"]:
        requirement = Requirement(definition)
        if requirement.marker is None or requirement.marker.evaluate():
            assert requirement.specifier.contains(versions[canonicalize_name(requirement.name)]), definition

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as workers:
        verified = list(workers.map(verify_artifact, packages))
    marker = "platform_system == 'Linux' and platform_machine == 'x86_64' and python_version == '3.11'"
    guarded = raw.replace(
        'created-by = "pip"',
        f'environments = ["{marker}"]\nrequires-python = "==3.11.*"\ncreated-by = "pip"',
        1,
    )
    parsed = tomllib.loads(guarded)
    assert parsed["packages"] == packages and parsed["environments"] == [marker]
    (output / LOCK_FILENAME).write_text(guarded, encoding="utf-8")
    (output / "pypi-verification.json").write_text(json.dumps(verified, indent=2) + "\n", encoding="utf-8")
    wrong_platform = guarded.replace("platform_system == 'Linux'", "platform_system == 'Windows'", 1)
    (work / "pylock.wrong-platform.toml").write_text(wrong_platform, encoding="utf-8")
    tampered = re.sub(r'(?<=sha256 = ")[a-f0-9]{64}', "0" * 64, guarded, count=1)
    assert tampered != guarded
    (work / "pylock.tampered.toml").write_text(tampered, encoding="utf-8")
    print(f"Verified {len(verified)} official non-yanked dependency artifacts with no advisory matches.")


def verify_dry_run(work, output):
    locked = tomllib.loads((output / LOCK_FILENAME).read_text(encoding="utf-8"))["packages"]
    report = json.loads((work / "dry-run.json").read_text(encoding="utf-8"))["install"]
    expected = {(canonicalize_name(entry["name"]), entry["version"]) for entry in locked}
    observed = {(canonicalize_name(entry["metadata"]["name"]), entry["metadata"]["version"]) for entry in report}
    assert observed == expected and len(report) == len(locked)
    print(f"Native resolver selected the complete {len(locked)}-package locked set.")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("work", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--check-dry-run", action="store_true")
    args = parser.parse_args()
    if args.check_dry_run:
        verify_dry_run(args.work, args.output)
    else:
        verify_lock(args.work, args.output)


if __name__ == "__main__":
    main()
