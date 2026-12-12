"""Pre-deployment preflight for the Vercel API project.

Run before deploying: `python scripts/check_deploy.py`
Checks that the entrypoint imports, the knowledge base resolves from the repo
root (as it will on Vercel) and that the seed files are present.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    failures: list[str] = []

    # 1. The Vercel entrypoint must import from a clean interpreter.
    code = (
        "import sys; sys.path.insert(0, 'api');"
        "from index import app;"
        "print('routes', len(app.routes))"
    )
    proc = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True)
    if proc.returncode != 0:
        failures.append(f"api/index.py failed to import:\n{proc.stderr.strip()}")
    else:
        print(f"entrypoint      OK  ({proc.stdout.strip()})")

    # 2. Seed files bundled by vercel.json includeFiles.
    expected = {"diseases": 16, "drugs": 57, "interactions": 68, "calculators": 11}
    for key, minimum in expected.items():
        path = ROOT / "data" / "seed" / f"{key}.json"
        if not path.exists():
            failures.append(f"missing seed file: {path.relative_to(ROOT)}")
            continue
        count = len(json.loads(path.read_text(encoding="utf-8")))
        status = "OK" if count >= minimum else "LOW"
        print(f"seed {key:<12} {status}  {count}")
        if count < minimum:
            failures.append(f"{key}.json has {count} entries, expected >= {minimum}")

    # 3. Writable runtime dir must not be the read-only repo tree on serverless.
    sys.path.insert(0, str(ROOT / "apps" / "api"))
    from app.core.config import settings  # noqa: E402

    os.environ.setdefault("VERCEL", "1")
    var_dir = settings.runtime_var_dir
    print(f"runtime var dir {var_dir}")
    if str(var_dir).startswith(str(ROOT)) and os.environ.get("VERCEL"):
        failures.append("runtime_var_dir points into the repo on Vercel (read-only)")

    if failures:
        print("\nFAILED")
        for f in failures:
            print(f"  - {f}")
        return 1
    print("\nready to deploy")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
