$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
$lock = 'lock-fixtures/pylock.windows-amd64-py312.toml'
$digest = (Get-FileHash -Algorithm SHA256 -LiteralPath $lock).Hash.ToLowerInvariant()
if ($digest -ne 'ad6a4cfda5f4e4f350fda78c92980d2d8c98f69a090ee01eead0dd3c689fe34a') {
    throw 'Unexpected Windows lock checksum'
}
$temporary = $env:RUNNER_TEMP
$bootstrap = Join-Path $temporary 'bootstrap.txt'
@'
pip==26.3 --hash=sha256:f3b60b20ffaadd4415ed7957212a38ac63fa4c5fa375bd0f4a797777940fad13
setuptools==84.2.1 --hash=sha256:ca140b45d5325a9478f880e351484f62fef15f336462e449ca0c03c873d589c2
'@ | Set-Content -LiteralPath $bootstrap -Encoding utf8
$wheelhouse = Join-Path $temporary 'wheelhouse'
$venv = Join-Path $temporary 'lvenv'
$output = Join-Path $temporary 'lock-results'
$requirements = Join-Path $temporary 'runtime-hashed.txt'
New-Item -ItemType Directory -Path $output | Out-Null
python -m pip --isolated --disable-pip-version-check install --index-url https://pypi.org/simple --require-hashes --only-binary=:all: --no-deps -r $bootstrap
python -m pip --isolated --disable-pip-version-check download --index-url https://pypi.org/simple --require-hashes --only-binary=:all: --no-deps --dest $wheelhouse -r $bootstrap
python -m pip --isolated --disable-pip-version-check download --no-deps --no-build-isolation --dest $wheelhouse -r $lock
@'
import platform
import sys
import tomllib
from pathlib import Path

assert sys.version_info[:2] == (3, 12)
assert platform.system() == 'Windows' and platform.machine() == 'AMD64'
packages = tomllib.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))['packages']
with Path(sys.argv[2]).open('w', encoding='utf-8') as output:
    for package in packages:
        artifact = package.get('sdist') or package['wheels'][0]
        print(f"{package['name']}=={package['version']} --hash=sha256:{artifact['hashes']['sha256']}", file=output)
'@ | python - $lock $requirements
python -m venv --without-pip $venv
$isolated = Join-Path $venv 'Scripts/python.exe'
python -m pip --python $isolated --isolated --disable-pip-version-check install --no-index --find-links $wheelhouse --require-hashes --no-deps -r $bootstrap
& $isolated -m pip --isolated --disable-pip-version-check install --no-index --find-links $wheelhouse --require-hashes --no-deps --no-build-isolation -r $requirements
& $isolated -m pip --isolated --disable-pip-version-check install --no-index --no-deps --no-build-isolation -e .
$receipt = Join-Path $output 'offline-check.txt'
& $isolated -m pip --isolated check | Tee-Object -FilePath $receipt
& $isolated -c "import flask, gevent, requests, PIL, playwright.sync_api; print('Runtime imports passed.')" | Tee-Object -FilePath $receipt -Append
& $isolated -m pip --isolated list --format=json | Set-Content -LiteralPath (Join-Path $output 'installed.json') -Encoding utf8
Copy-Item -LiteralPath $lock -Destination $output
