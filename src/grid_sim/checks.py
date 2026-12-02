import argparse
import subprocess
import sys
from collections.abc import Sequence


def _run_step(name: str, cmd: Sequence[str]) -> int:
    print(f"\n==> {name}: {' '.join(cmd)}")
    result = subprocess.run(cmd, check=False)
    return result.returncode


def main(argv: Sequence[str] | None = None) -> int:
    """Run ruff, mypy, and pytest in one command."""
    parser = argparse.ArgumentParser(
        prog="check",
        description="Run ruff, mypy, and pytest.",
    )
    parser.add_argument(
        "--fix",
        action="store_true",
        help="Auto-fix ruff lint issues and format files.",
    )
    parser.add_argument(
        "--fast",
        action="store_true",
        help="Skip pytest and only run ruff and mypy.",
    )
    parser.add_argument(
        "-x",
        "--fail-fast",
        action="store_true",
        help="Stop after the first failing check.",
    )
    args = parser.parse_args(argv)

    py = sys.executable
    ruff_check = [py, "-m", "ruff", "check", "."]
    ruff_format = [py, "-m", "ruff", "format", "."]
    if args.fix:
        ruff_check.insert(4, "--fix")
    else:
        ruff_format.insert(4, "--check")

    steps: list[tuple[str, list[str]]] = [
        ("Ruff Lint", ruff_check),
        ("Ruff Format", ruff_format),
        ("Mypy", [py, "-m", "mypy", "src/", "--ignore-missing-imports"]),
    ]
    if not args.fast:
        steps.append(("Pytest", [py, "-m", "pytest", "-v"]))

    failures: list[str] = []
    for name, cmd in steps:
        code = _run_step(name, cmd)
        if code != 0:
            failures.append(name)
            if args.fail_fast:
                return code

    if failures:
        print(f"\nFailed: {', '.join(failures)}", file=sys.stderr)
        return 1

    print("\nAll checks passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
