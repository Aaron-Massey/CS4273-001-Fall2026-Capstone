import sys
from pathlib import Path

from grid_sim.launcher import _user_manual_path


def test_user_manual_path_uses_meipass_when_frozen(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, "_MEIPASS", str(tmp_path), raising=False)
    assert _user_manual_path() == tmp_path / "user_manual.md"


def test_user_manual_path_defaults_to_repo_root(monkeypatch):
    monkeypatch.delattr(sys, "_MEIPASS", raising=False)
    manual_path = _user_manual_path()
    assert manual_path.name == "user_manual.md"
    assert manual_path.is_file()


def test_release_workflow_covers_six_64bit_targets_and_assets():
    repo_root = Path(__file__).resolve().parents[1]
    workflow = (repo_root / ".github" / "workflows" / "release.yml").read_text(
        encoding="utf-8"
    )
    pyproject = (repo_root / "pyproject.toml").read_text(encoding="utf-8")

    assert "types: [published]" in workflow
    assert "workflow_dispatch:" in workflow
    assert "uv run --python 3.13 --with pyinstaller pyinstaller" in workflow
    assert "src/grid_sim/missions" in workflow
    assert "user_manual.md" in workflow
    assert "softprops/action-gh-release" in workflow
    assert "pyinstaller" not in pyproject.lower()

    for os_name, arch in (
        ("windows", "x64"),
        ("windows", "arm64"),
        ("macos", "x64"),
        ("macos", "arm64"),
        ("linux", "x64"),
        ("linux", "arm64"),
    ):
        assert f"os: {os_name}" in workflow
        assert f"arch: {arch}" in workflow
