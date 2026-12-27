# SPDX-License-Identifier: GPL-3.0-only
"""Failure-path integration tests for the real disk writer and compiler protocol."""
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
from tempfile import TemporaryDirectory

binary = Path(sys.argv[1]).resolve()
compiler = Path(shutil.which(os.environ.get("ZOV", "zov")) or os.environ["ZOV"]).resolve()
original = b"fn demo(ok: bool) void = { if (ok == true) {}; };\n"
other = b"// edited by another writer\n" + original

# Only the POSIX fault-injection cases need a script executable as the compiler.
# The wrapper delegates to the pinned compiler before changing one result.
wrapper = r'''
import os
from pathlib import Path
import subprocess
import sys

mode = os.environ["ZOVLINT_CASE"]
path = Path(sys.argv[-1])
staged = ".zovlint-" in path.name
semantic = "--analysis-v1" in sys.argv
real = subprocess.run([os.environ["REAL_ZOV"], *sys.argv[1:]], stdout=subprocess.PIPE, check=True)
data = real.stdout
if not staged and not semantic and mode == "bad-syntax":
    data = b"ZOV-SYNTAX 3\nT 5 1\nEND 0\n"
if not staged and not semantic and mode == "bad-metadata":
    data = data.replace(b"END 0", b"B 0 1 invalid\nEND 0")
if not staged and semantic:
    if mode == "wrong-version":
        data = data.replace(b"ZOV-ANALYSIS 1 ", b"ZOV-ANALYSIS 2 ")
    if mode == "wrong-size":
        data = b"ZOV-ANALYSIS 1 0\nEND 0\n"
    if mode == "partial":
        data = data[:data.index(b"END ")]
    if mode == "trailing":
        data += b"END 0\n"
    if mode == "wrong-count":
        data = data.replace(b"END 1", b"END 3")
    if mode in ("bad-offset", "bad-type", "bad-binding", "bad-owner", "conflict", "repeat"):
        header, fact, end = data.splitlines()
        fields = fact.split()
        if mode == "bad-offset":
            fields[1] = str(int(fields[1]) + 1).encode()
        if mode == "bad-type":
            fields[4] = b"unknown"
        if mode == "bad-binding":
            fields[3] = b"99999"
        if mode == "bad-owner":
            fields[-1] = b"4"
        if mode in ("conflict", "repeat"):
            if mode == "conflict":
                fields[4] = b"integer"
            header = header + b"\n" + fact
            end = b"END 2"
        data = b"\n".join([header, b" ".join(fields), end, b""])
    if mode == "replace-before-staging":
        other = path.with_suffix(".other")
        other.write_bytes(path.read_bytes())
        other.replace(path)
    if mode == "change-source":
        path.write_bytes(b"// edited by another writer\n" + path.read_bytes())
if staged:
    if mode == "parse-reject" and not semantic:
        sys.exit(1)
    if semantic:
        if mode == "check-reject":
            sys.exit(1)
        if mode == "type-changed":
            data = data.replace(b" bool ", b" integer ")
        if mode == "facts-disappear":
            data = data.splitlines()[0] + b"\nEND 0\n"
        if mode == "changed-candidate":
            path.write_bytes(path.read_bytes() + b"// changed\n")
        if mode == "stale":
            dest = Path(os.environ["ORIGINAL"])
            dest.write_bytes(b"// edited by another writer\n" + dest.read_bytes())
        if mode == "replace":
            dest = Path(os.environ["ORIGINAL"])
            other = dest.with_suffix(".other")
            other.write_bytes(dest.read_bytes())
            other.replace(dest)
sys.stdout.buffer.write(data)
if mode == "bad-exit" and semantic:
    sys.exit(1)
'''

with TemporaryDirectory(prefix="zovlint failures ") as directory:
    root = Path(directory)
    path = root / "sample.zov"
    path.write_bytes(original)
    adapter = root / "compiler with spaces"

    def check(mode, name=path, status=2, expected=original):
        args = [binary, "--json", "--fix", name.name]
        result = subprocess.run(
            args, cwd=root, timeout=60, capture_output=True,
            env={**os.environ, "ZOVLINT_CASE": mode, "REAL_ZOV": str(compiler),
                 "ZOV": str(adapter if mode else compiler), "ORIGINAL": str(path)},
        )
        assert result.returncode == status, (mode, result.returncode, result.stdout, result.stderr)
        assert not result.stdout, (mode, result.stdout)
        if status:
            assert result.stderr, mode
        assert path.read_bytes() == expected, mode
        assert not list(root.glob("*.zovlint-*")), mode

    path.chmod(stat.S_IREAD)
    try:
        check("")
    finally:
        path.chmod(stat.S_IREAD | stat.S_IWRITE)
    linked = root / "linked.zov"
    os.link(path, linked)
    check("", linked)
    linked.unlink()
    if os.name != "nt":
        fifo = root / "pipe.zov"
        os.mkfifo(fifo)
        check("", fifo)
        linked.symlink_to(path.name)
        check("", linked)
        assert linked.is_symlink()
        linked.unlink()

        import fcntl
        with path.open("r+b") as locked:
            fcntl.lockf(locked, fcntl.LOCK_EX | fcntl.LOCK_NB)
            check("")

        adapter.write_text("#!/usr/bin/env python3\n" + wrapper)
        adapter.chmod(0o700)
        for case in (
            "bad-syntax", "bad-metadata", "wrong-version", "wrong-size", "partial", "trailing",
            "wrong-count", "bad-offset", "bad-binding", "bad-type", "bad-owner",
            "bad-exit", "parse-reject", "check-reject", "type-changed", "facts-disappear",
            "changed-candidate", "replace", "replace-before-staging",
        ):
            check(case)
        for case in ("change-source", "stale"):
            check(case, expected=other)
            path.write_bytes(original)
        check("conflict", status=0)
        check("repeat", status=0, expected=original.replace(b" == true", b""))

print("zovlint publication and failure tests passed")
