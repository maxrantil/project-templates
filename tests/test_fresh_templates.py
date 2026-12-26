# ABOUTME: Copies each template the way the README says and runs its own checks
# ABOUTME: Needs git, jq, pre-commit, uv, cargo, cargo-audit and shfmt on PATH

import json
import os
import re
import subprocess
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
TEMPLATES = sorted(path.name for path in ROOT.glob("*-project"))
SETUP_SCRIPT = "scripts/setup-github-protection.sh"
SHFMT_CI_OPTIONS = ["-d", "-i", "4", "-ci", "-sr"]
BLOCKED_TOOL = "Claude"
ATTRIBUTION_ERROR = "Remove AI/agent attribution"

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


def run(cwd: Path, *cmd: str, **extra_env: str) -> subprocess.CompletedProcess[str]:
    """Run a command in cwd, isolated from the caller's git and Python setup."""
    env = {
        key: value
        for key, value in os.environ.items()
        if key not in {"VIRTUAL_ENV", "SKIP"} and not key.startswith("GIT_")
    }
    env |= {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1", **extra_env}
    return subprocess.run(
        cmd, cwd=cwd, env=env, capture_output=True, text=True, check=False
    )


def run_ok(cwd: Path, *cmd: str, **extra_env: str) -> str:
    """Run a command and fail the test with its output if it fails."""
    result = run(cwd, *cmd, **extra_env)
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
        workflow = yaml.safe_load(path.read_text())
        # YAML 1.1 parses the bare key `on` as True.
        if "pull_request" not in workflow[True]:
            continue
        for job_id, job in workflow["jobs"].items():
            caller = job.get("name", job_id)
            if "uses" not in job:
                names.add(caller)
                continue
            match = re.search(r"/([\w-]+)-reusable\.yml@", job["uses"])
            assert match, f"Unexpected reusable workflow: {job['uses']}"
            inner = REUSABLE_JOB_NAMES[match.group(1)]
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


def run_attribution_hook(project: Path) -> subprocess.CompletedProcess[str]:
    """Stage everything and run only the attribution hook."""
    run_ok(project, "git", "add", "-A")
    return run(project, "pre-commit", "run", "no-ai-attribution")


@pytest.mark.parametrize("color", ["auto", "always"])
def test_attribution_in_files_is_blocked(project: Path, color: str) -> None:
    run_ok(project, "git", "config", "color.ui", color)
    (project / "NOTES.md").write_text(f"Generated with {BLOCKED_TOOL}\n")
    result = run_attribution_hook(project)
    assert result.returncode != 0
    assert ATTRIBUTION_ERROR in result.stdout + result.stderr


def test_attribution_after_non_text_bytes_is_blocked(project: Path) -> None:
    line = f"Generated with {BLOCKED_TOOL}\n".encode()
    (project / "NOTES.md").write_bytes(b"caf\xe9\n" + line)
    result = run_attribution_hook(project)
    assert ATTRIBUTION_ERROR in result.stdout + result.stderr


def test_removing_attribution_is_allowed(project: Path) -> None:
    notes = project / "NOTES.md"
    notes.write_text(f"Generated with {BLOCKED_TOOL}\nkept\n")
    run_ok(project, "git", "add", "-A")
    commit = ["git", "commit", "-m", "test: add notes"]
    run_ok(project, *commit, SKIP="no-ai-attribution")
    notes.write_text("kept\n")
    result = run_attribution_hook(project)
    assert result.returncode == 0, result.stdout + result.stderr


def test_mentioning_guidelines_file_is_allowed(project: Path) -> None:
    (project / "NOTES.md").write_text("See CLAUDE.md for the workflow\n")
    result = run_attribution_hook(project)
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize(
    ("line", "blocked"), [("Generated with", True), ("See", False)]
)
def test_attribution_in_pushed_commits_is_checked(
    project: Path, line: str, blocked: bool
) -> None:
    """CI has nothing staged; it passes pre-commit the range of the pull request."""
    skip = {"SKIP": "no-ai-attribution"}
    run_ok(project, "git", "commit", "-m", "chore: initial commit", **skip)
    run_ok(project, "git", "switch", "-c", "feat/notes")
    tool = BLOCKED_TOOL if blocked else "the guide"
    (project / "NOTES.md").write_text(f"{line} {tool}\n")
    run_ok(project, "git", "add", "-A")
    run_ok(project, "git", "commit", "-m", "feat: add notes", **skip)
    refs = ["--from-ref", "master", "--to-ref", "HEAD"]
    result = run(project, "pre-commit", "run", "no-ai-attribution", *refs)
    output = result.stdout + result.stderr
    assert (result.returncode != 0) == blocked, output
    assert (ATTRIBUTION_ERROR in output) == blocked, output


def test_dated_handoff_can_be_committed(project: Path) -> None:
    handoff = "docs/implementation/SESSION-HANDOFF-1-2026-01-01.md"
    assert run(project, "git", "check-ignore", handoff).returncode == 1


@pytest.mark.parametrize("template", TEMPLATES)
def test_required_workflows_run_on_reopened_prs(template: str) -> None:
    for path in (ROOT / template / ".github/workflows").glob("*.yml"):
        trigger = yaml.safe_load(path.read_text())[True].get("pull_request") or {}
        types = trigger.get("types", ["opened", "synchronize", "reopened"])
        assert {"opened", "synchronize", "reopened"} <= set(types), path.name


def test_required_checks_match_reported_checks(project: Path) -> None:
    contexts = protection_config(project)["required_status_checks"]["contexts"]
    assert set(contexts) == reported_checks(project)


def test_setup_script_api_calls(project: Path, tmp_path: Path) -> None:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    calls = tmp_path / "calls"
    gh = bin_dir / "gh"
    gh.write_text(f'#!/bin/sh\necho "$*" >> "{calls}"\n')
    gh.chmod(0o755)
    script = f"echo y | ./{SETUP_SCRIPT} --owner example --repo repo"
    run_ok(project, "bash", "-c", script, PATH=f"{bin_dir}:{os.environ['PATH']}")
    made = calls.read_text().splitlines()
    repo = "api repos/example/repo"
    assert f"{repo}/branches/master/protection --method PUT --input -" in made
    assert f"{repo}/vulnerability-alerts --method PUT" in made
    assert f"{repo}/automated-security-fixes --method PUT" in made
    permissions = [call for call in made if "actions/permissions/workflow" in call]
    assert len(permissions) == 1
    assert "default_workflow_permissions=read" in permissions[0]
    assert "can_approve_pull_request_reviews=false" in permissions[0]
    assert "security_and_analysis" not in calls.read_text()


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
    doc = ["cargo", "doc", "--no-deps", "--document-private-items"]
    run_ok(project, *doc, RUSTDOCFLAGS="-D warnings")
    run_ok(project, "cargo", "audit")


def test_rust_ci_runs_each_command_once() -> None:
    commands = [
        " ".join(step["run"].split()[:2])
        for path in (ROOT / "rust-project/.github/workflows").glob("*.yml")
        for job in yaml.safe_load(path.read_text())["jobs"].values()
        for step in job.get("steps", [])
        if "run" in step
    ]
    assert sorted(commands) == sorted(set(commands))
    assert "cargo install" not in commands


@pytest.mark.parametrize(
    "script", ["tests/validate_customization.sh", "tests/test_customization_e2e.sh"]
)
def test_customization_scripts_run_to_the_end(script: str) -> None:
    output = run_ok(ROOT, f"./{script}")
    assert re.search(r"Tests failed:\s+0", output), output
