import argparse
import os
import re
import subprocess
import sys
from collections.abc import Sequence

_ANSI_ESCAPE_RE = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")


def _strip_ansi(text: str) -> str:
    return _ANSI_ESCAPE_RE.sub("", text)


_STEP_LABELS = {
    "Ruff Lint": "`ruff check .`",
    "Ruff Format": "`ruff format --check .`",
    "Mypy": "`mypy src/ --ignore-missing-imports`",
    "Pytest": "`pytest -v`",
}


def _summarize_output(name: str, output: str, returncode: int) -> str:
    clean = _strip_ansi(output)
    lines = [line.strip() for line in clean.splitlines() if line.strip()]

    if name == "Ruff Lint":
        for line in reversed(lines):
            if "All checks passed" in line:
                return "0 errors"
            match = re.match(r"Found (\d+) error", line)
            if match:
                count = int(match.group(1))
                return f"{count} {'error' if count == 1 else 'errors'}"
    elif name == "Ruff Format":
        reformatted = 0
        unchanged = 0
        for line in reversed(lines):
            both = re.match(
                r"(\d+) files? (?:would be )?reformatted,\s*(\d+) files? (?:already formatted|left unchanged)",
                line,
            )
            if both:
                reformatted = int(both.group(1))
                unchanged = int(both.group(2))
                total = reformatted + unchanged
                return f"{unchanged}/{total} files formatted"
            single = re.match(
                r"(\d+) files? (?:already formatted|left unchanged)", line
            )
            if single:
                total = int(single.group(1))
                return f"{total}/{total} files formatted"
    elif name == "Mypy":
        for line in reversed(lines):
            ok = re.match(r"Success: no issues found in (\d+) source files?", line)
            if ok:
                return f"0 errors ({ok.group(1)} source files checked)"
            err = re.match(
                r"Found (\d+) errors? in \d+ files? \(checked (\d+) source files?\)",
                line,
            )
            if err:
                count = int(err.group(1))
                noun = "error" if count == 1 else "errors"
                return f"{count} {noun} ({err.group(2)} source files checked)"
    elif name == "Pytest":
        summary_line = ""
        coverage_pct = ""
        for line in reversed(lines):
            if not summary_line:
                match = re.search(r"=+\s*(.+?)\s*=+$", line)
                if match and any(
                    word in match.group(1) for word in ("passed", "failed", "error")
                ):
                    summary_line = match.group(1)
            if not coverage_pct and line.startswith("TOTAL "):
                cov_match = re.search(r"(\d+%)$", line)
                if cov_match:
                    coverage_pct = cov_match.group(1)
        if summary_line:
            passed = (
                int(m.group(1))
                if (m := re.search(r"(\d+) passed", summary_line))
                else 0
            )
            failed = (
                int(m.group(1))
                if (m := re.search(r"(\d+) failed", summary_line))
                else 0
            )
            errors = (
                int(m.group(1)) if (m := re.search(r"(\d+) error", summary_line)) else 0
            )
            total = passed + failed + errors
            parts = [f"{passed}/{total} passed", f"{failed} failed"]
            if errors:
                parts.append(f"{errors} errors")
            if coverage_pct:
                parts.append(f"Coverage: {coverage_pct}")
            return ", ".join(parts)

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

    print("\n## Testing (`uv run check`)")
    for name, code, summary in results:
        mark = "x" if code == 0 else " "
        label = _STEP_LABELS.get(name, name)
        print(f"- [{mark}] {label}: {summary}")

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
