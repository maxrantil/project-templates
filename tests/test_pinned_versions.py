# ABOUTME: Tests the monthly check that compares pinned versions with the latest releases
# ABOUTME: Lookups and gh are replaced by stubs, so nothing reaches the network

import importlib.util
import io
import json
import os
import re
import runpy
import subprocess
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / ".github/scripts/check_pinned_versions.py"
WORKFLOW = ROOT / ".github/workflows/check-pinned-versions.yml"

spec = importlib.util.spec_from_file_location("check_pinned_versions", SCRIPT)
assert spec and spec.loader
pins = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pins)

HOOKS = "https://github.com/pre-commit/pre-commit-hooks"


def write(root: Path, path: str, text: str) -> None:
    (root / path).parent.mkdir(parents=True, exist_ok=True)
    (root / path).write_text(text)


@pytest.mark.parametrize(
    ("path", "text", "expected"),
    [
        (
            ".github/workflows/a.yml",
            "run: uvx --with pyyaml==6.0.5 pytest@9.2.0 -v",
            {("pypi", "pyyaml", "6.0.5"), ("pypi", "pytest", "9.2.0")},
        ),
        (
            "x-project/.github/workflows/a.yml",
            "      gitleaks-version: '8.30.1'",
            {("git", "https://github.com/gitleaks/gitleaks", "8.30.1")},
        ),
        (
            ".github/workflows/a.yml",
            f"uses: owner/action/sub@{'a' * 40}  # v2.91.10",
            {("git", "https://github.com/owner/action", "2.91.10")},
        ),
        (
            "x-project/.pre-commit-config.yaml",
            f"  - repo: {HOOKS}\n    rev: v5.0.0\n  # - repo: {HOOKS}\n  #   rev: v0.1.6\n",
            {("git", HOOKS, "5.0.0")},
        ),
        (".github/workflows/a.yml", "uses: actions/checkout@v4", set()),
        (
            ".github/workflows/a.yml",
            "run: pip install coverage[toml]==7.4.0 tool==1.2.0.post1",
            {("pypi", "coverage", "7.4.0"), ("pypi", "tool", "1.2.0")},
        ),
        (".github/workflows/a.yml", "  # run: pip install old==1.0.0", set()),
    ],
    ids=[
        "python",
        "gitleaks",
        "action",
        "hooks",
        "major-tag",
        "extras-and-post-release",
        "comment",
    ],
)
def test_pins_are_found(tmp_path: Path, path: str, text: str, expected: set) -> None:
    write(tmp_path, path, text)
    assert set(pins.find_pins(tmp_path)) == expected


def test_no_pin_in_this_repository_is_missed() -> None:
    found = {(name, version) for _, name, version in pins.find_pins(ROOT)}
    names = {name for name, _ in found}
    assert {"pre-commit", "pytest", "shfmt-py", HOOKS} <= names
    assert "https://github.com/gitleaks/gitleaks" in names
    assert "https://github.com/taiki-e/install-action" in names
    versions = {version for _, version in found}
    for path in pins.pinned_files(ROOT):
        for line in path.read_text().splitlines():
            if not line.lstrip().startswith("#"):
                for version in re.findall(r"\d+\.\d+\.\d+(?:\.\d+)*", line):
                    assert version in versions, f"{path}: {line.strip()}"


@pytest.mark.parametrize(
    ("current", "latest", "older"),
    [
        ("1.9.0", "1.10.0", True),
        ("3.7.0.1", "3.8.0", True),
        ("1.2", "1.2.0", False),
        ("1.2.0", "1.2.0", False),
        ("2.0.0", "1.9.9", False),
    ],
)
def test_versions_are_compared_as_numbers(
    current: str, latest: str, older: bool
) -> None:
    assert (pins.version_key(current) < pins.version_key(latest)) is older


def test_latest_tag_ignores_prereleases_and_other_tags() -> None:
    tags = ["v1.9.0", "v1.10.0", "v2.0.0-rc1", "v2", "nightly", "tool-9.9.9"]
    listing = "".join(f"{'a' * 40}\trefs/tags/{tag}\n" for tag in tags)
    assert pins.newest_tag(listing) == "1.10.0"


def test_no_usable_tag_is_an_error() -> None:
    with pytest.raises(ValueError, match="version tag"):
        pins.newest_tag("")


def stub_pypi(monkeypatch: pytest.MonkeyPatch, version: str) -> list[str]:
    """Answer every PyPI request with this version and return the requested URLs."""
    urls: list[str] = []

    def urlopen(url: str, timeout: int) -> io.BytesIO:
        urls.append(url)
        return io.BytesIO(json.dumps({"info": {"version": version}}).encode())

    monkeypatch.setattr(pins.urllib.request, "urlopen", urlopen)
    return urls


@pytest.mark.parametrize(
    ("published", "expected"), [("1.2.3", "1.2.3"), ("1.2.0.post1", "1.2.0")]
)
def test_latest_python_release(
    published: str, expected: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    urls = stub_pypi(monkeypatch, published)
    assert pins.latest_version("pypi", "tool") == expected
    assert urls == ["https://pypi.org/pypi/tool/json"]


@pytest.mark.parametrize("published", ["2.0.0rc1", "x | y", ""])
def test_unusable_python_release_is_an_error(
    published: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    stub_pypi(monkeypatch, published)
    with pytest.raises(ValueError, match="Unexpected version"):
        pins.latest_version("pypi", "tool")


def test_latest_tag_of_a_repository(tmp_path: Path) -> None:
    def git(*args: str) -> None:
        settings = [
            "user.name=Test",
            "user.email=t@example.com",
            "core.hooksPath=/dev/null",
        ]
        options = [word for setting in settings for word in ("-c", setting)]
        subprocess.run(["git", *options, *args], cwd=tmp_path, check=True)

    git("init", "-q")
    git("commit", "-q", "--allow-empty", "-m", "chore: base")
    git("tag", "v1.9.0")
    git("tag", "-a", "v1.10.0", "-m", "annotated")
    git("branch", "v9.9.9")
    assert pins.latest_version("git", str(tmp_path)) == "1.10.0"


def test_failed_repository_lookup_is_an_error(tmp_path: Path) -> None:
    with pytest.raises(subprocess.CalledProcessError):
        pins.latest_version("git", str(tmp_path / "missing"))


def test_script_reports_on_this_repository(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def ls_remote(command: list[str], **_: object) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(command, 0, "0\trefs/tags/v9999.0.0\n", "")

    stub_pypi(monkeypatch, "0.0.1")
    monkeypatch.setattr(subprocess, "run", ls_remote)
    runpy.run_path(str(SCRIPT), run_name="__main__")
    output = capsys.readouterr().out
    assert "| `gitleaks/gitleaks` |" in output
    assert "`shell-project/.pre-commit-config.yaml`" in output
    # Newer than the latest release is not behind
    assert "`pytest`" not in output


def test_report_lists_only_outdated_pins(tmp_path: Path) -> None:
    write(
        tmp_path, ".github/workflows/a.yml", "run: pip install old==1.0.0 same==2.0.0"
    )
    write(tmp_path, "x-project/.github/workflows/b.yml", "run: pip install old==1.0.0")
    latest = {"old": "1.1.0", "same": "2.0.0"}
    report = pins.report(tmp_path, lambda kind, name: latest[name])
    rows = [line for line in report.splitlines() if line.startswith("| `")]
    files = "`.github/workflows/a.yml`, `x-project/.github/workflows/b.yml`"
    assert rows == [f"| `old` | 1.0.0 | 1.1.0 | {files} |"]


def test_report_is_empty_when_everything_is_current(tmp_path: Path) -> None:
    write(tmp_path, ".github/workflows/a.yml", "run: pip install same==2.0.0")
    assert pins.report(tmp_path, lambda kind, name: "2.0.0") == ""


def test_finding_no_pins_is_an_error(tmp_path: Path) -> None:
    """A moved file must not look like everything being up to date."""
    with pytest.raises(ValueError, match="No pinned versions"):
        pins.report(tmp_path, lambda kind, name: "1.0.0")


# Answers `gh issue list` from OPEN_ISSUES, using the caller's --jq filter (last argument).
GH_STUB = """#!/bin/sh
echo "$*" >> gh_calls
for last; do :; done
if [ "$2" = list ]; then echo "$OPEN_ISSUES" | jq -r "$last"; fi
"""
TITLE = "chore: update pinned tool versions"
CREATE = f"issue create --title {TITLE} --body-file {{report}}"


@pytest.mark.parametrize(
    ("script", "open_issues", "code", "action"),
    [
        ("print('| old |')", [], 0, CREATE),
        ("print('| old |')", [{"number": 5, "title": "x"}], 0, CREATE),
        (
            "print('| old |')",
            [{"number": 7, "title": TITLE}],
            0,
            "issue edit 7 --body-file {report}",
        ),
        ("pass", [], 0, None),
        (
            "pass",
            [{"number": 7, "title": TITLE}],
            0,
            "issue close 7 --comment All pinned versions are current.",
        ),
        ("raise SystemExit('lookup failed')", [], 1, None),
    ],
    ids=["new", "other-issue", "update", "current", "close", "failed"],
)
def test_workflow_keeps_one_issue(
    tmp_path: Path, script: str, open_issues: list[dict], code: int, action: str | None
) -> None:
    write(tmp_path, ".github/scripts/check_pinned_versions.py", script)
    write(tmp_path, "bin/gh", GH_STUB)
    (tmp_path / "bin/gh").chmod(0o755)
    [job] = yaml.safe_load(WORKFLOW.read_text())["jobs"].values()
    [step] = [step["run"] for step in job["steps"] if "run" in step]
    env = os.environ | {
        "PATH": f"{tmp_path / 'bin'}:{os.environ['PATH']}",
        "OPEN_ISSUES": json.dumps(open_issues),
        "GITHUB_STEP_SUMMARY": str(tmp_path / "summary"),
        "RUNNER_TEMP": str(tmp_path),
    }
    result = subprocess.run(
        ["bash", "-e", "-c", step],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == code, result.stdout + result.stderr
    report = tmp_path / "report.md"
    calls = tmp_path / "gh_calls"
    lines = calls.read_text().splitlines() if calls.exists() else []
    if code:
        assert lines == []
        return
    # gh finds nothing for `app/github-actions`, so each run would open another issue
    listing = "issue list --state open --author github-actions[bot] --limit 100 "
    assert lines[0].startswith(listing)
    assert lines[1:] == ([action.format(report=report)] if action else [])
    if script != "pass":
        assert report.read_text() == "| old |\n"
        assert (tmp_path / "summary").read_text() == "| old |\n"


def test_workflow_can_only_write_issues() -> None:
    workflow = yaml.safe_load(WORKFLOW.read_text())
    assert workflow["permissions"] == {"contents": "read", "issues": "write"}
    # YAML 1.1 parses the bare key `on` as True.
    assert set(workflow[True]) == {"schedule", "workflow_dispatch"}
    [schedule] = workflow[True]["schedule"]
    assert re.fullmatch(r"\d+ \d+ \d+ \* \*", schedule["cron"]), "Not monthly"
    [job] = workflow["jobs"].values()
    [step] = [step for step in job["steps"] if "run" in step]
    assert step["env"] == {"GH_TOKEN": "${{ github.token }}"}
