#!/usr/bin/env bash
set -euo pipefail

target=$1
compiler=$2
python=$3
suffix=
if [[ "$target" == windows-* ]]; then
    suffix=.exe
fi

"$python" - "$target" <<'PYCODE'
import platform
import sys

os_name = {"Darwin": "macos", "Linux": "linux", "Windows": "windows"}[platform.system()]
cpu = platform.machine().lower()
arch = {"amd64": "x86_64", "arm64": "aarch64"}.get(cpu, cpu)
actual = f"{os_name}-{arch}"
if actual != sys.argv[1]:
    sys.exit(f"Expected {sys.argv[1]}, got {actual}")
PYCODE

export ZOV="$compiler"
scratch=$(mktemp -d)
trap 'rm -rf "$scratch"' EXIT
source="$PWD/src/edit_plan.zov"
(cd "$scratch" && "$compiler" test "$source")
prefix="$scratch/install prefix"
"$compiler" pkg install . --prefix "$prefix"
linter="$prefix/bin/zovlint$suffix"
"$python" tests/smoke.py "$linter"

# Keep the first-party library usable with the default lint rules.
"$python" - "$linter" <<'PYTHON'
from pathlib import Path
import subprocess
import sys

files = sorted(Path("compiler/lib/std").glob("*.zov"))
if not files:
    sys.exit("compiler standard library is missing")
result = subprocess.run([sys.argv[1], "--json", *files], check=True, capture_output=True)
if result.stdout:
    sys.stderr.buffer.write(result.stdout)
    sys.exit(1)
PYTHON

mkdir -p dist "$scratch/stage/bin" "$scratch/stage/share/licenses/zovlint" "$scratch/unpacked"
cp "$linter" "$scratch/stage/bin/zovlint$suffix"
cp LICENSE "$scratch/stage/share/licenses/zovlint/LICENSE"
tar -czf "dist/zovlint-${target}.tar.gz" -C "$scratch/stage" bin share
tar -xzf "dist/zovlint-${target}.tar.gz" -C "$scratch/unpacked"
test -f "$scratch/unpacked/share/licenses/zovlint/LICENSE"
"$python" tests/smoke.py "$scratch/unpacked/bin/zovlint$suffix"
