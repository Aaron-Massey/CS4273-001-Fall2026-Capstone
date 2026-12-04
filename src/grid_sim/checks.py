import argparse
import os
import re
import subprocess
import sys
from collections.abc import Sequence

_ANSI_ESCAPE_RE = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")


def _strip_ansi(text: str) -> str:
    return _ANSI_ESCAPE_RE.sub("", text)


def _summarize_output(name: str, output: str, returncode: int) -> str:
    clean = _strip_ansi(output)
    lines = [line.strip() for line in clean.splitlines() if line.strip()]

    if name == "Ruff Lint":
        for line in reversed(lines):
            if "All checks passed" in line or line.startswith("Found "):
                return line
    elif name == "Ruff Format":
        for line in reversed(lines):
            if (
                "already formatted" in line
                or "would be reformatted" in line
                or "reformatted" in line
            ):
                return line
    elif name == "Mypy":
        for line in reversed(lines):
            if line.startswith(("Success:", "Found ")):
                return line
    elif name == "Pytest":
        summary = ""
        coverage_pct = ""
        for line in reversed(lines):
            if not summary:
                match = re.search(r"=+\s*(.+?)\s*=+$", line)
                if match and any(
                    word in match.group(1) for word in ("passed", "failed", "error")
                ):
                    summary = match.group(1)
            if not coverage_pct and line.startswith("TOTAL "):
                cov_match = re.search(r"(\d+%)$", line)
                if cov_match:
                    coverage_pct = cov_match.group(1)
        if summary and coverage_pct:
            return f"{summary} (coverage: {coverage_pct})"
        if summary:
            return summary

    return "passed" if returncode == 0 else f"failed (exit code {returncode})"


def _color_env() -> dict[str, str]:
    env = os.environ.copy()
    if sys.stdout.isatty() and "NO_COLOR" not in env:
        env["FORCE_COLOR"] = "1"
        env["CLICOLOR_FORCE"] = "1"
        env["MYPY_FORCE_COLOR"] = "1"
    return env


def _run_step(name: str, cmd: Sequence[str]) -> tuple[int, str]:
    print(f"\n==> {name}: {' '.join(cmd)}")
    result = subprocess.run(
        cmd,
        check=False,
        capture_output=True,
        text=True,
        env=_color_env(),
    )
    if result.stdout:
        print(result.stdout, end="" if result.stdout.endswith("\n") else "\n")
    if result.stderr:
        print(
            result.stderr,
            end="" if result.stderr.endswith("\n") else "\n",
            file=sys.stderr,
        )
    combined = f"{result.stdout}\n{result.stderr}"
    return result.returncode, _summarize_output(name, combined, result.returncode)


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
    parser.add_argument(
        "--html",
        action="store_true",
        help="Generate an HTML coverage report in htmlcov/.",
    )
    args = parser.parse_args(argv)

    py = sys.executable
    ruff_check = [py, "-m", "ruff", "check", "."]
    ruff_format = [py, "-m", "ruff", "format", "."]
    if args.fix:
        ruff_check.insert(4, "--fix")
    else:
        ruff_format.insert(4, "--check")

    pytest_cmd = [
        py,
        "-m",
        "pytest",
        "-v",
        "--cov=grid_sim",
        "--cov-report=term-missing",
    ]
    if args.html:
        pytest_cmd.append("--cov-report=html")
    if sys.stdout.isatty() and "NO_COLOR" not in os.environ:
        pytest_cmd.append("--color=yes")

    steps: list[tuple[str, list[str]]] = [
        ("Ruff Lint", ruff_check),
        ("Ruff Format", ruff_format),
        ("Mypy", [py, "-m", "mypy", "src/", "--ignore-missing-imports"]),
    ]
    if not args.fast:
        steps.append(("Pytest", pytest_cmd))

    results: list[tuple[str, int, str]] = []
    for name, cmd in steps:
        code, summary = _run_step(name, cmd)
        results.append((name, code, summary))
        if code != 0 and args.fail_fast:
            break

    print("\n" + "=" * 50)
    print("Check Summary")
    print("=" * 50)
    for name, code, summary in results:
        mark = "x" if code == 0 else " "
        print(f"- [{mark}] {name}: {summary}")

    if args.html and not args.fast:
        print("HTML coverage report: htmlcov/index.html")

    failures = [name for name, code, _ in results if code != 0]
    if failures:
        print(f"\nFailed: {', '.join(failures)}", file=sys.stderr)
        return 1

    print("\nAll checks passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
