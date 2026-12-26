# ABOUTME: Copies each template the way the README says and runs its own checks
# ABOUTME: Needs git, pre-commit, uv, cargo and shfmt on PATH

import json
import os
import re
import subprocess
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
TEMPLATES = ["python-project", "shell-project", "rust-project"]
SETUP_SCRIPT = "scripts/setup-github-protection.sh"
SHFMT_CI_OPTIONS = ["-d", "-i", "4", "-ci", "-sr"]
BLOCKED_TOOL = "Claude"

# Job names inside the reusable workflows in maxrantil/.github.
REUSABLE_JOB_NAMES = {
    "block-ai-attribution": ["Detect AI Attribution Markers"],
    "conventional-commit-check": ["Check Conventional Commits"],
    "pr-title-check": ["Validate PR Title Format"],
    "pre-commit-check": ["Run Pre-commit Hooks"],
    "python-test": ["Run Test Suite"],
    "secret-scan": ["Scan for Secrets"],
    "session-handoff-check": ["Check Session Handoff Documentation"],
    "shell-quality": ["ShellCheck", "Shell Format Check"],
}


def run(cwd: Path, *cmd: str) -> subprocess.CompletedProcess[str]:
    """Run a command in cwd, isolated from any active virtual environment."""
    env = {k: v for k, v in os.environ.items() if k != "VIRTUAL_ENV"}
    return subprocess.run(
        cmd, cwd=cwd, env=env, capture_output=True, text=True, check=False
    )


def run_ok(cwd: Path, *cmd: str) -> str:
    """Run a command and fail the test with its output if it fails."""
    result = run(cwd, *cmd)
    output = result.stdout + result.stderr
    assert result.returncode == 0, f"{' '.join(cmd)} failed:\n{output}"
    return output


def copy_template(template: str, dest: Path) -> Path:
    """Copy a template with the README command and set up git and hooks."""
    dest.mkdir()
    run_ok(ROOT, "cp", "-r", f"{template}/.", str(dest))
    for artifact in [".venv", "target", "uv.lock", "Cargo.lock"]:
        run_ok(dest, "rm", "-rf", artifact)
    run_ok(dest, "git", "init", "-q", "-b", "master")
    run_ok(dest, "git", "config", "user.name", "Template Test")
    run_ok(dest, "git", "config", "user.email", "test@example.com")
    run_ok(dest, "pre-commit", "install")
    run_ok(dest, "git", "add", "-A")
    return dest


@pytest.fixture(params=TEMPLATES)
def project(request: pytest.FixtureRequest, tmp_path: Path) -> Path:
    return copy_template(request.param, tmp_path / "project")


def reported_checks(project: Path) -> set[str]:
    """Return the check names GitHub reports for the project's PR workflows."""
    names: set[str] = set()
    for path in (project / ".github/workflows").glob("*.yml"):
        for job_id, job in yaml.safe_load(path.read_text())["jobs"].items():
            caller = job.get("name", job_id)
            if "uses" not in job:
                names.add(caller)
                continue
            match = re.search(r"/([\w-]+)-reusable\.yml@", job["uses"])
            assert match, f"Unexpected reusable workflow: {job['uses']}"
            inner = REUSABLE_JOB_NAMES.get(match.group(1), [])
            names.update(f"{caller} / {name}" for name in inner)
    return names


def protection_config(project: Path) -> dict:
    """Return the branch protection payload with default script values."""
    script = (project / SETUP_SCRIPT).read_text()
    default = re.search(r"^REQUIRED_REVIEWERS=(\d+)$", script, re.MULTILINE)
    payload = re.search(r"<< ?EOF\n(\{.*?\n\})\nEOF", script, re.DOTALL)
    assert default and payload
    return json.loads(payload.group(1).replace("$REQUIRED_REVIEWERS", default.group(1)))


@pytest.mark.parametrize("template", TEMPLATES)
def test_readme_copy_command_includes_dotfiles(template: str) -> None:
    readme = (ROOT / "README.md").read_text()
    assert f"cp -r {template}/. " in readme
    assert f"cp -r {template}/* " not in readme


def test_first_commit_passes_hooks(project: Path) -> None:
    run_ok(project, "git", "commit", "-m", "chore: initial commit from template")


def test_commit_message_format_is_enforced(project: Path) -> None:
    result = run(project, "git", "commit", "-m", "Initial commit from template")
    assert result.returncode != 0
    assert "Use conventional commit format" in result.stdout + result.stderr


def test_attribution_in_files_is_blocked(project: Path) -> None:
    (project / "NOTES.md").write_text(f"Generated with {BLOCKED_TOOL}\n")
    run_ok(project, "git", "add", "NOTES.md")
    result = run(project, "pre-commit", "run", "no-ai-attribution")
    assert result.returncode != 0


def test_required_checks_match_reported_checks(project: Path) -> None:
    contexts = protection_config(project)["required_status_checks"]["contexts"]
    assert contexts
    assert set(contexts) <= reported_checks(project)


def test_solo_maintainer_can_merge_by_default(project: Path) -> None:
    reviews = protection_config(project)["required_pull_request_reviews"]
    assert reviews["required_approving_review_count"] == 0


def test_shell_scripts_match_ci_format(project: Path) -> None:
    scripts = [str(path) for path in project.rglob("*.sh")]
    run_ok(project, "shfmt", *SHFMT_CI_OPTIONS, *scripts)


def test_python_ci_commands_pass(tmp_path: Path) -> None:
    project = copy_template("python-project", tmp_path / "project")
    run_ok(project, "uv", "sync")
    run_ok(project, "uv", "run", "pytest", "--cov", "--cov-report=term-missing")


def test_shell_ci_commands_pass(tmp_path: Path) -> None:
    project = copy_template("shell-project", tmp_path / "project")
    run_ok(project, "./validate-workflow.sh")
    run_ok(project, "./example-script.sh")


def test_rust_ci_commands_pass(tmp_path: Path) -> None:
    project = copy_template("rust-project", tmp_path / "project")
    run_ok(project, "cargo", "fmt", "--check")
    clippy = ["cargo", "clippy", "--all-targets", "--all-features"]
    run_ok(project, *clippy, "--", "-D", "warnings")
    run_ok(project, "cargo", "test")
