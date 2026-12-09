#!/usr/bin/env python3
"""Fail-closed pull request path classification for the linter matrix."""
import os
import subprocess
import sys


def classify(paths):
    documentation = {"README.md", "SPEC.md", "LICENSE", ".github/pull_request_template.md", "AGENTS.md", "CONTRIBUTING.md"}
    for path in paths:
        if not path or path.startswith("/") or ".." in path.split("/"):
            return True
        if path in documentation or (path.startswith("docs/") and path.endswith(".md")):
            continue
        return True
    return not paths


def parse_name_status(data):
    raw = data.split(b"\0")
    paths, i = [], 0
    while i < len(raw) and raw[i]:
        status = raw[i].decode("ascii", "strict")
        i += 1
        if status[:1] not in ("A", "M", "D", "T", "U", "R", "C"):
            raise ValueError("unknown git status")
        for _ in range(2 if status[:1] in ("R", "C") else 1):
            path = raw[i].decode("utf-8", "strict")
            i += 1
            if not path:
                raise ValueError("truncated or empty path in diff")
            paths.append(path)
    if not paths:
        raise ValueError("empty or unparseable diff")
    return paths


def changed_paths(base, head):
    subprocess.run(["git", "fetch", "--no-tags", "origin", base, head], check=True)
    raw = subprocess.run(["git", "diff", "--name-status", "-z", "--find-renames", "--find-copies", base, head, "--"], check=True, stdout=subprocess.PIPE).stdout
    return parse_name_status(raw)


if __name__ == "__main__":
    try:
        if os.environ.get("GITHUB_EVENT_NAME") != "pull_request":
            print("true")
            raise SystemExit(0)
        base, head = os.environ["BASE_SHA"], os.environ["HEAD_SHA"]
        if not base or not head:
            raise ValueError("missing base/head SHA")
        print("true" if classify(changed_paths(base, head)) else "false")
    except Exception as exc:
        print(f"change classification failed; running CI: {exc}", file=sys.stderr)
        print("true")
