"""Check rule ranges, configuration, reporting, and read-only behavior."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

binary = Path(sys.argv[1]).resolve()

with TemporaryDirectory(prefix="zovlint-") as directory:
    root = Path(directory)

    def run(*args, status=0):
        p = subprocess.run([binary, *args], cwd=root, capture_output=True, timeout=20)
        assert p.returncode == status, (p.returncode, p.stdout, p.stderr)
        return p

    # Generate whitespace violations here so repository whitespace checks pass.
    bad = root / "bad.zov"
    original = b"fn main() void = {\n\tif(true) {}; \r\n};"
    bad.write_bytes(original)
    findings = [json.loads(line) for line in run("--json", bad.name).stdout.splitlines()]
    assert len(findings) == 4, findings
    assert {d["id"]: (d["line"], d["column"], d["start"], d["end"]) for d in findings} == {
        "ZL001": (2, 1, 19, 20),
        "ZL002": (2, 14, 32, 33),
        "ZL003": (3, 3, 37, 37),
        "ZL004": (2, 4, 22, 22),
    }, findings
    assert all(d["version"] == 1 and d["path"] == bad.name and
               d["severity"] == "warning" for d in findings)
    assert b"[ZL004]" in run(bad.name).stdout

    malformed = root / "malformed.zov"
    malformed.write_text(
        "fn broken_one() void = { let value = ; };\n"
        "fn recovered() void = {};\n"
        "fn broken_two() void = { let value = ; };\n"
    )
    rejected = run("--json", malformed.name, status=2)
    assert not rejected.stdout, rejected.stdout
    assert rejected.stderr.count(b"compiler rejected syntax [E0202]") == 2, rejected.stderr

    good = root / "good.zov"
    good.write_bytes(
        b'use /* if( */ <if(test).h> as c;\r\n'
        b'// while(\r\n/* for( */\r\n'
        b'fn main() void = { let s = "match(\\" if("; if (true) {}; };\r\n'
    )
    assert not run("--json", good.name).stdout

    config = root / "severity.conf"
    config.write_text("# Exercise both overrides\nZL001 = error\nZL003 = off\n")
    result = run("--json", "--config", config.name, bad.name, status=1)
    levels = {d["id"]: d["severity"] for d in map(json.loads, result.stdout.splitlines())}
    assert levels == {"ZL001": "error", "ZL002": "warning", "ZL004": "warning"}
    assert bad.read_bytes() == original
    assert run(bad.name, "missing.zov", status=2).stderr
    for invalid in ("ZL001 = warn\n", "ZL099 = error\n", "ZL001 = off\nZL001 = error\n"):
        config.write_text(invalid)
        result = run("--json", "--config", config.name, bad.name, status=2)
        assert not result.stdout and result.stderr

print("zovlint smoke tests passed")
