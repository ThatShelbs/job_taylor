"""
Run every check CI runs, in parallel, and print one line per check.

    python scripts/check.py            # everything
    python scripts/check.py --build    # also rebuild frontend/dist (do this after a frontend change)

The test files are split into independent groups so the whole gate takes about as
long as its slowest part. Exits 1 if anything fails, with that check's output.
"""

import argparse
import os
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND, FRONTEND = ROOT / "backend", ROOT / "frontend"
WORKERS = max(2, min(6, (os.cpu_count() or 4) // 2))


def pytest_groups() -> dict[str, list[str]]:
    """The test files, dealt into a few similar groups per folder (tests don't share state between files)."""
    groups = {}
    for folder, parts in (("api", 3), ("pipeline", 2), ("search", 4)):
        files = [str(f) for f in sorted((BACKEND / "tests" / folder).glob("test_*.py"))]
        groups.update({f"{folder} {i + 1}/{parts}": files[i::parts] for i in range(parts) if files[i::parts]})
    known = sum(len(g) for g in groups.values())
    if known != len(list((BACKEND / "tests").rglob("test_*.py"))):
        sys.exit("A test file sits outside tests/{api,pipeline,search}; add its folder to pytest_groups().")
    return groups


def checks() -> list[tuple[str, list[str], Path]]:
    py, npm = sys.executable, shutil.which("npm") or "npm"
    out = [(f"pytest {name}", [py, "-m", "pytest", "-q", "-p", "no:cacheprovider", *files], BACKEND)
           for name, files in pytest_groups().items()]
    # CI loads every test file in one process, where two files with the same name clash; the groups above can't see that.
    out.append(("pytest loads as one suite", [py, "-m", "pytest", "-q", "--collect-only", "-p", "no:cacheprovider"], BACKEND))
    out.append(("ruff", [py, "-m", "ruff", "check", "backend", "scripts", "examples"], ROOT))
    out.append(("no personal data", [py, "scripts/check_no_personal_data.py"], ROOT))
    if (FRONTEND / "node_modules").is_dir():
        out += [(f"frontend {name}", [npm, "run", name], FRONTEND) for name in ("typecheck", "lint", "test")]
    else:
        print("skipped: frontend checks (run `npm ci` in frontend first)")
    return out


def run(name: str, cmd: list[str], cwd: Path) -> tuple[str, int, float, str]:
    start = time.monotonic()
    done = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return name, done.returncode, time.monotonic() - start, (done.stdout + done.stderr).strip()


def main() -> None:
    parser = argparse.ArgumentParser(description="Run every CI check in parallel.")
    parser.add_argument("--build", action="store_true", help="also rebuild frontend/dist, after the checks pass")
    args = parser.parse_args()
    start, failed = time.monotonic(), []
    with ThreadPoolExecutor(WORKERS) as pool:
        for job in as_completed([pool.submit(run, *c) for c in checks()]):
            name, code, seconds, output = job.result()
            summary = next((ln.strip() for ln in reversed(output.splitlines()) if "passed" in ln), "")
            print(f"{'ok  ' if code == 0 else 'FAIL'} {name} ({seconds:.0f}s) {summary}", flush=True)
            if code:
                failed.append((name, output))
    if args.build and not failed:
        name, code, seconds, output = run("build", [shutil.which("npm") or "npm", "run", "build"], FRONTEND)
        print(f"{'ok  ' if code == 0 else 'FAIL'} {name} ({seconds:.0f}s)")
        if code:
            failed.append((name, output))
    for name, output in failed:
        print(f"\n===== {name} =====\n{output[-6000:]}")
    print(f"\n{'FAILED: ' + ', '.join(n for n, _ in failed) if failed else 'All checks passed'} in {time.monotonic() - start:.0f}s")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
