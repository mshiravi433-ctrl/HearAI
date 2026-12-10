"""Build the file lists for a git-less Vercel deployment.

Vercel's "files" deployment API needs every file inline. The whole repo is
small (~700 KB tracked), so we can ship the exact tree two ways:

  api  -> api/index.py, requirements.txt, apps/api/**, data/seed/**
  web  -> apps/web/**, packages/shared/**, package.json, package-lock.json

Output: JSON files under .vercel-payload/ consumed by the deploy step.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / ".vercel-payload"

API_PATTERNS = ["api/index.py", "requirements.txt", "apps/api/", "data/seed/"]
WEB_PATTERNS = ["apps/web/", "packages/shared/", "package.json", "package-lock.json"]

SKIP_DIRS = {"node_modules", ".venv", "__pycache__", ".next", ".next-build", ".git", "var"}


def tracked() -> list[str]:
    out = subprocess.run(
        ["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True
    ).stdout
    return [line for line in out.splitlines() if line]


def select(files: list[str], patterns: list[str]) -> list[str]:
    chosen = []
    for f in files:
        if any(part in SKIP_DIRS for part in Path(f).parts):
            continue
        for pat in patterns:
            if f == pat or (pat.endswith("/") and f.startswith(pat)):
                chosen.append(f)
                break
    return chosen


def build(name: str, patterns: list[str], files: list[str]) -> None:
    chosen = select(files, patterns)
    payload = []
    total = 0
    for f in chosen:
        data = (ROOT / f).read_text(encoding="utf-8")
        total += len(data.encode())
        payload.append({"file": f, "data": data})
    OUT.mkdir(exist_ok=True)
    target = OUT / f"{name}.json"
    target.write_text(json.dumps(payload), encoding="utf-8")
    print(f"{name:4} {len(payload):3} files  {total/1024:7.1f} KB  -> {target.relative_to(ROOT)}")
    for entry in payload:
        print(f"      {entry['file']}")


def main() -> None:
    files = tracked()
    build("api", API_PATTERNS, files)
    build("web", WEB_PATTERNS, files)


if __name__ == "__main__":
    main()
