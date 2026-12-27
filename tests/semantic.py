# SPDX-License-Identifier: GPL-3.0-only
"""Exercise checked facts, byte ranges and validated fixes with the pinned compiler."""
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
from tempfile import TemporaryDirectory

binary = Path(sys.argv[1]).resolve()
compiler = Path(shutil.which(os.environ.get("ZOV", "zov")) or os.environ["ZOV"]).resolve()
assert compiler.is_file(), compiler
source = """// π in a comment, not a column
fn demo(flag: bool, n: usize, p: nullable *u8, number: f64) usize = {
    if (n == n) {};
    if (flag != flag) {};
    if (flag == true) {};
    while (flag != false) { break; };
    if (flag /* keep me */ == true) {};
    if (flag == false) {};
    if (number == number) {};
    if (!flag) {};
    if (flag == true && flag) {};
    let _q = p!;
    let _raw = n as *u8;
    let _nullable = n as nullable *u8;
    let _plain = n as u64;
    let _msg = "if (flag == true)";
    return n;
};
""".encode()
# The injected tab below is between tokens, outside line indentation.
simple = (b"fn demo(ok: bool) void = {\n"
          b"    if (ok == true) {};\n"
          b"    while (ok\t!= false) { break; };\n};\n")
fixed = simple.replace(b" == true", b"").replace(b"\t!= false", b"")


def records(run):
    return [json.loads(line) for line in run.stdout.splitlines()]


def check_spans(run, path, data, expected):
    found = records(run)
    assert len(found) == len(expected), found
    lines = data.splitlines(keepends=True)
    for item, (rule, line, token) in zip(found, expected):
        offset = sum(map(len, lines[:line - 1]))
        column = lines[line - 1].index(token)
        assert item["version"] == 1 and item["path"] == path.name
        assert (item["id"], item["severity"]) == (rule, "warning"), item
        assert (item["line"], item["column"]) == (line, column + 1), item
        assert (item["start"], item["end"]) == (offset + column, offset + column + len(token)), item
        assert item["message"]


with TemporaryDirectory(prefix="zovlint semantic ") as directory:
    root = Path(directory)

    def run(*args, status=0, env=None):
        result = subprocess.run(
            [binary, *args], cwd=root, capture_output=True, timeout=60,
            env={**os.environ, "ZOV": str(compiler), **(env or {})},
        )
        assert result.returncode == status, (args, result.returncode, result.stdout, result.stderr)
        return result

    def file(name, data):
        path = root / name
        path.write_bytes(data)
        return path

    expected = [
        ("ZL008", 3, b"=="), ("ZL008", 4, b"!="), ("ZL009", 5, b"=="),
        ("ZL009", 6, b"!="), ("ZL009", 7, b"=="), ("ZL010", 12, b"!"),
        ("ZL011", 13, b"as"), ("ZL011", 14, b"as"),
    ]
    path = file("a file.zov", source)
    assert not run("--json", path.name).stdout
    checked = run("--semantic", "--json", path.name)
    check_spans(checked, path, source, expected)
    assert run("--semantic", "--json", path.name).stdout == checked.stdout
    assert path.read_bytes() == source
    assert b"warning [ZL010]" in run("--semantic", path.name).stdout

    crlf = source.replace(b"if (n ", "if (/* π */ n ".encode()).replace(b"\n", b"\r\n")
    dash = file("-odd & name.zov", crlf)
    check_spans(run("--compiler", compiler, "--semantic", "--json", "--", dash.name,
                    env={"ZOV": "absent"}), dash, crlf, expected)
    assert dash.read_bytes() == crlf

    config = file("rules.conf", b"ZL008 = off\nZL009 = error\nZL011 = off\n")
    result = run("--semantic", "--json", "--config", config.name, path.name, status=1)
    assert [(d["id"], d["severity"]) for d in records(result)] == [
        ("ZL009", "error")] * 3 + [("ZL010", "warning")]
    assert [d["id"] for d in records(run("--config", config.name, "--json", path.name, status=1))] == [
        "ZL009"] * 3
    assert path.read_bytes() == source
    result = run("--config", config.name, "--json", "missing.zov", path.name, status=2)
    assert len(records(result)) == 3 and result.stderr
    for invalid in [b"ZL009 = caution\n", b"ZL010 = off\nZL010 = error\n", b"ZL007 = off\n"]:
        config.write_bytes(invalid)
        assert not run("--config", config.name, "--fix", "--json", path.name, status=2).stdout
        assert path.read_bytes() == source

    # A float can be NaN. Different variables, a prefix !, inverted
    # conditions and larger expressions are not positive identities.
    clean = file("clean.zov", b"""fn test_it(x: f64, a: bool, b: bool, p: *i32) void = {
    if (x != x) {};
    if (a == b) {};
    if (a == false) {};
    if (a != true) {};
    if (!a) {};
    if (a == true && b) {};
    let _n = p as usize;
    let _s = "if (a == true) p!";
    // if (a == true) {};
};
""")
    before = clean.read_bytes()
    assert not run("--fix", "--json", clean.name).stdout
    assert clean.read_bytes() == before

    # Only a guard for this resolved variable and its first direct use qualifies.
    guards = file("guards.zov", b"""fn guarded(p: nullable *u8, q: nullable *u8, flag: bool) void = {
    if (p != null) { let _safe = p!; };
    if (p == null) { return; };
    let _safe = p!;
    if (p == null) { return; };
    let _wrong = q!;
    if (flag) {} else if (p == null) { return; };
    let _conditional = p!;
    if (p == null) {};
    let _empty = p!;
    if (p == null) { return; };
    let _after = true;
    let _later = p!;
};
""")
    checked = run("--semantic", "--json", guards.name)
    check_spans(checked, guards, guards.read_bytes(), [
        ("ZL010", line, b"!") for line in [6, 8, 10, 13]
    ])
    walk = file("walk.zov", b"""fn touch() void = {};
fn loop_guard(raw: nullable *i32) i32 = {
    let mut p = raw;
    let mut sum = 0;
    while (p != null) {
        sum += (*p!);
        p = null;
        let _invalidated = p!;
    };
    if (null != raw) { let _checked = raw!; };
    if (raw != null) { touch(); let _later = raw!; };
    return sum;
};
""")
    checked = run("--semantic", "--json", walk.name)
    assert [(d["id"], d["line"]) for d in records(checked)] == [("ZL010", 8), ("ZL010", 11)]
    shadows = file("shadows.zov", b"""fn f(flag: bool) void = {
    if (flag == true) {
        let mut flag: i32 = 3;
        if (flag == flag) {};
    } else { let n = 1; if (n == n) {}; };
    if (flag != false) {};
};
""")
    result = run("--fix", "--json", shadows.name)
    assert b"applied 2" in result.stderr
    check_spans(result, shadows, shadows.read_bytes(), [
        ("ZL008", 4, b"=="), ("ZL008", 5, b"=="),
    ])

    for idx, bad in enumerate([
        b"fn broken() void = { let a = ; };\n",
        b"fn broken(n: i32) void = { if (n) {}; };\n",
        b"fn broken() &i32 = { let x = 3; return &x; };\n",
        b"use missing_module;\n",
        b"\0",
    ]):
        data = simple + bad
        broken = file(f"invalid{idx}.zov", data)
        rejected = run("--fix", "--json", broken.name, status=2)
        assert rejected.stderr and not rejected.stdout, rejected
        assert broken.read_bytes() == data
    assert not run("--semantic", "--json", "--compiler", "absent-zov", path.name, status=2).stdout

    # Ranges after a rewrite belong to the actual published bytes.
    after = crlf.replace(b"if (flag == true) {}", b"if (flag) {}", 1)
    after = after.replace(b"while (flag != false)", b"while (flag)")
    changed = run("--fix", "--json", "--", dash.name)
    assert dash.read_bytes() == after and b"applied 2" in changed.stderr
    check_spans(changed, dash, after, expected[:2] + expected[4:])
    assert run("--fix", "--json", "--", dash.name).stdout == changed.stdout
    assert dash.read_bytes() == after

    positive = file("positive.zov", simple)
    config.write_bytes(b"ZL009 = off\n")
    assert not run("--fix", "--json", "--config", config.name, positive.name).stdout
    assert positive.read_bytes() == simple
    config.write_bytes(b"ZL009 = error\n")
    positive.chmod(0o640)
    changed = run("--fix", "--json", "--config", config.name, positive.name)
    assert not changed.stdout and b"applied 2" in changed.stderr
    assert positive.read_bytes() == fixed
    if os.name != "nt":
        assert stat.S_IMODE(positive.stat().st_mode) == 0o640
    assert not run("--fix", positive.name).stderr

    # A separate failing file cannot roll back or silence a committed edit.
    first = file("first.zov", simple)
    partial = run("--fix", "--json", first.name, broken.name, status=2)
    assert b"applied 2" in partial.stderr and first.read_bytes() == fixed
    assert broken.read_bytes() == data
    for name, data in [
        ("import.zov", b"use std::math;\n" + simple),
        ("generated.zov", b"// Code generated by tools. DO NOT EDIT.\n" + simple),
        ("comment.zov", simple.replace(b" ==", b" /* keep */ ==").replace(b"!= ", b"!=\n ")),
    ]:
        advisory = file(name, data)
        assert [d["id"] for d in records(run("--fix", "--json", name))] == ["ZL009", "ZL009"]
        assert advisory.read_bytes() == data
    assert not list(root.glob("*.zovlint-*"))

print("zovlint semantic and validated fix tests passed")
