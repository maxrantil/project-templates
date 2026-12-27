# ABOUTME: Copies each template the way the README says and runs its own checks
# ABOUTME: Needs git, jq, pre-commit, yamllint, uv, cargo, cargo-audit and shfmt on PATH

import json
import os
import re
import subprocess
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
TEMPLATES = sorted(path.name for path in ROOT.glob("*-project"))
TEMPLATE_CHECKS = ROOT / ".github/workflows/validate-templates.yml"
SETUP_SCRIPT = "scripts/setup-github-protection.sh"
SHFMT_CI_OPTIONS = ["-d", "-i", "4", "-ci", "-sr"]
BLOCKED_TOOL = "Claude"
ATTRIBUTION_ERROR = "AI/agent attribution"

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


@pytest.fixture(params=[*TEMPLATES, "."])
def hook_project(request: pytest.FixtureRequest, tmp_path: Path) -> Path:
    """Return a repository with each template's hooks, and with this repository's own."""
    if request.param != ".":
        return copy_template(request.param, tmp_path / "project")
    dest = tmp_path / "project"
    dest.mkdir()
    run_ok(ROOT, "cp", ".pre-commit-config.yaml", str(dest))
    run_ok(dest, "git", "init", "-q", "-b", "master")
    run_ok(dest, "git", "config", "user.name", "Template Test")
    run_ok(dest, "git", "config", "user.email", "test@example.com")
    run_ok(dest, "git", "add", "-A")
    return dest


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


def test_template_checks_run_on_every_pull_request() -> None:
    """A required check that is filtered out never reports and blocks the merge."""
    # YAML 1.1 parses the bare key `on` as True.
    trigger = yaml.safe_load(TEMPLATE_CHECKS.read_text())[True]["pull_request"]
    assert trigger == {"branches": ["master"]}


def test_template_check_jobs_always_report() -> None:
    """GitHub counts a skipped required job as passed, and waits for a renamed one."""
    jobs = yaml.safe_load(TEMPLATE_CHECKS.read_text())["jobs"].values()
    # Branch protection on master refers to these names.
    assert {job["name"] for job in jobs} == {
        "Test Fresh Template Copies",
        "Validate Python Template",
        "Validate Shell Template",
        "Validate Rust Template",
        "Check Template Consistency",
    }
    for job in jobs:
        assert not {"if", "needs", "strategy"} & set(job), job["name"]


def run_check_step(root: Path, job: str, name: str) -> subprocess.CompletedProcess[str]:
    """Run one shell step of the template checks in root, as GitHub does."""
    steps = yaml.safe_load(TEMPLATE_CHECKS.read_text())["jobs"][job]["steps"]
    [step] = [step for step in steps if step.get("name") == name]
    assert not {"if", "continue-on-error"} & set(step), f"{name} may not block"
    return run(root, "bash", "-e", "-c", step["run"])


YAML_STEP = "Validate workflow YAML syntax"
CONFIG_STEP = "Validate pre-commit config"
STANDALONE_STEP = "Check for standalone workflows (should use reusables)"
DOCS_STEP = "Check all templates have workflow documentation"
STANDARD_STEP = "Check all templates have standard workflows"
BRANCH_STEP = "Verify reusable workflow references use @master"
HEADER_STEP = "Check for ABOUTME headers in workflows"


@pytest.mark.parametrize(
    ("job", "step", "workflow", "content"),
    [
        (
            f"validate-{language}-template",
            STANDALONE_STEP,
            f"{language}-project/.github/workflows/{workflow}.yml",
            "# ABOUTME: Test\njobs:\n  check:\n    runs-on: ubuntu-latest\n",
        )
        for language in ["python", "shell", "rust"]
        for workflow in [
            "block-ai-attribution",
            "pr-title-check",
            "pre-commit-validation",
            "protect-master",
        ]
    ]
    + [
        (f"validate-{language}-template", step, f"{language}-project/{file}", content)
        for language in ["python", "shell", "rust"]
        for step, file, content in [
            (YAML_STEP, ".github/workflows/commit-format.yml", "name: [\n"),
            (CONFIG_STEP, ".pre-commit-config.yaml", "repos: 1\n"),
        ]
    ]
    + [
        (
            "validate-consistency",
            step,
            f"{language}-project/.github/workflows/{file}",
            content,
        )
        for language in ["python", "shell", "rust"]
        for step, file, content in [
            (DOCS_STEP, "README.md", None),
            (STANDARD_STEP, "commit-format.yml", None),
            (STANDARD_STEP, "secret-scan.yml", None),
            (BRANCH_STEP, "commit-format.yml", "    uses: owner/repo/x.yml@main\n"),
            (HEADER_STEP, "commit-format.yml", "name: Test\n"),
        ]
    ],
)
def test_template_checks_fail_on_problems(
    tmp_path: Path, job: str, step: str, workflow: str, content: str | None
) -> None:
    """A check that only prints a warning does not block a merge."""
    for template in TEMPLATES:
        workflows = f"{template}/.github/workflows"
        (tmp_path / workflows).parent.mkdir(parents=True)
        run_ok(ROOT, "cp", "-r", workflows, str(tmp_path / workflows))
        run_ok(
            ROOT, "cp", f"{template}/.pre-commit-config.yaml", f"{tmp_path}/{template}"
        )
    result = run_check_step(tmp_path, job, step)
    assert result.returncode == 0, result.stdout

    if content is None:
        (tmp_path / workflow).unlink()
    else:
        (tmp_path / workflow).write_text(content)
    result = run_check_step(tmp_path, job, step)
    assert result.returncode == 1, result.stdout
    errors = [line for line in result.stdout.splitlines() if "❌ ERROR" in line]
    assert len(errors) == 1
    template, file = Path(workflow).parts[0], Path(workflow).name
    assert file in errors[0] or f"@main reference in {template}" in errors[0]


def unpinned_tools(script: str) -> list[str]:
    """Return Python tools installed without an exact version.

    A command that uses pip, pipx or uv in a way this function does not know is
    returned whole, so that a new form cannot go unchecked.
    """
    found: list[str] = []
    for command in re.split(r"\n|&&|\|\|?|;", script.replace("\\\n", " ")):
        if not re.search(r"\b(pip3?|pipx|uvx?)\b", command):
            continue
        install = re.search(r"\b(?:pip3?|pipx|uv tool) install (.+)", command)
        runner = re.search(r"\b(?:uvx|(?:uv tool|pipx) run) (.+)", command)
        if install:
            words = install.group(1).split()
            tools = [word for word in words if not word.startswith("-")]
        elif runner:
            words = re.sub(r"(--with|--from)=", r"\1 ", runner.group(1)).split()
            tools = []
            while words and words[0].startswith("-"):
                if words.pop(0) in {"--with", "--from"}:
                    tools.append(words.pop(0))
            if "--from" not in runner.group(1):
                tools += words[:1]
        else:
            tools = []
        if not tools:
            found.append(command.strip())
        found += [
            tool for tool in tools if not re.fullmatch(r"[\w-]+(==|@)\d[\w.]*", tool)
        ]
    return found


def test_template_check_tools_are_pinned() -> None:
    """A new release of a Python tool must not block unrelated pull requests."""
    jobs = yaml.safe_load(TEMPLATE_CHECKS.read_text())["jobs"].values()
    scripts = [step["run"] for job in jobs for step in job["steps"] if "run" in step]
    assert any("uvx " in script for script in scripts)
    assert [tool for script in scripts for tool in unpinned_tools(script)] == []


@pytest.mark.parametrize(
    "command",
    [
        "pip install ruff",
        "pip install -q ruff==1.0 mypy",
        "python -m pip install ruff",
        "pip install \\\n  ruff",
        "pip install -r requirements.txt",
        "uv pip install ruff",
        "uv tool install ruff>=1.0",
        "pipx install ruff",
        "pipx run ruff",
        "uv tool run ruff",
        "uvx ruff check .",
        "uvx ruff@latest check .",
        "uvx --from ruff ruff check .",
        "uvx --with=ruff pytest@9.2.0",
        "uvx --with pyyaml pytest@9.2.0",
        "uv run --with ruff pytest",
        "uvx pytest@9.2.0 tests && uvx ruff check .",
        "uvx ruff@1.0 . ; uv tool run mypy",
    ],
)
def test_unpinned_tools_are_found(command: str) -> None:
    assert unpinned_tools(command)


@pytest.mark.parametrize(
    "command",
    [
        "pip install --quiet ruff==1.0 mypy==2.0",
        "uv tool install ruff==1.0",
        "uvx --with pyyaml==6.0.5 pytest@9.2.0 -n auto tests",
        "uvx --from ruff==1.0 ruff check .",
        "pip install ruff==1.0 && pip install mypy==2.0",
        "sudo apt-get install -y shellcheck",
    ],
)
def test_pinned_tools_are_accepted(command: str) -> None:
    assert unpinned_tools(command) == []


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
def test_attribution_in_files_is_blocked(hook_project: Path, color: str) -> None:
    run_ok(hook_project, "git", "config", "color.ui", color)
    (hook_project / "NOTES.md").write_text(f"Generated with {BLOCKED_TOOL}\n")
    result = run_attribution_hook(hook_project)
    assert result.returncode != 0
    assert ATTRIBUTION_ERROR in result.stdout + result.stderr


def test_attribution_after_non_text_bytes_is_blocked(hook_project: Path) -> None:
    line = f"Generated with {BLOCKED_TOOL}\n".encode()
    (hook_project / "NOTES.md").write_bytes(b"caf\xe9\n" + line)
    result = run_attribution_hook(hook_project)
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
    hook_project: Path, line: str, blocked: bool
) -> None:
    """CI has nothing staged; it passes pre-commit the range of the pull request."""
    skip = {"SKIP": "no-ai-attribution"}
    run_ok(hook_project, "git", "commit", "-m", "chore: initial commit", **skip)
    run_ok(hook_project, "git", "switch", "-c", "feat/notes")
    tool = BLOCKED_TOOL if blocked else "the guide"
    (hook_project / "NOTES.md").write_text(f"{line} {tool}\n")
    run_ok(hook_project, "git", "add", "-A")
    run_ok(hook_project, "git", "commit", "-m", "feat: add notes", **skip)
    refs = ["--from-ref", "master", "--to-ref", "HEAD"]
    result = run(hook_project, "pre-commit", "run", "no-ai-attribution", *refs)
    output = result.stdout + result.stderr
    assert (result.returncode != 0) == blocked, output
    assert (ATTRIBUTION_ERROR in output) == blocked, output


def test_attribution_hook_compares_with_the_fork_point(hook_project: Path) -> None:
    """Lines that only the base branch has since removed are not the PR's changes."""
    skip = {"SKIP": "no-ai-attribution"}
    notes = hook_project / "NOTES.md"
    notes.write_text(f"Generated with {BLOCKED_TOOL}\n")
    run_ok(hook_project, "git", "add", "-A")
    run_ok(hook_project, "git", "commit", "-m", "chore: initial commit", **skip)
    run_ok(hook_project, "git", "switch", "-c", "feat/other")
    (hook_project / "OTHER.md").write_text("Unrelated\n")
    run_ok(hook_project, "git", "add", "OTHER.md")
    run_ok(hook_project, "git", "commit", "-m", "feat: add other", **skip)
    run_ok(hook_project, "git", "switch", "master")
    notes.write_text("Clean\n")
    run_ok(hook_project, "git", "add", "NOTES.md")
    run_ok(hook_project, "git", "commit", "-m", "fix: clean notes", **skip)
    # pre-commit skips the hook if the changed files are not checked out
    run_ok(hook_project, "git", "switch", "feat/other")
    refs = ["--from-ref", "master", "--to-ref", "HEAD"]
    output = run_ok(hook_project, "pre-commit", "run", "no-ai-attribution", *refs)
    assert "Skipped" not in output


def test_attribution_hook_fails_when_changes_cannot_be_compared(
    hook_project: Path,
) -> None:
    skip = {"SKIP": "no-ai-attribution"}
    run_ok(hook_project, "git", "commit", "-m", "chore: initial commit", **skip)
    run_ok(hook_project, "git", "switch", "--orphan", "unrelated")
    run_ok(hook_project, "git", "restore", "-s", "master", ".pre-commit-config.yaml")
    (hook_project / "NOTES.md").write_text(f"Generated with {BLOCKED_TOOL}\n")
    run_ok(hook_project, "git", "add", "NOTES.md", ".pre-commit-config.yaml")
    run_ok(hook_project, "git", "commit", "-m", "feat: unrelated", **skip)
    refs = ["--from-ref", "master", "--to-ref", "HEAD"]
    result = run(hook_project, "pre-commit", "run", "no-ai-attribution", *refs)
    assert result.returncode != 0
    assert "Could not read the changes" in result.stdout + result.stderr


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


def run_setup_script(
    project: Path, tmp_path: Path, failing: str = "none"
) -> tuple[subprocess.CompletedProcess[str], list[str]]:
    """Run the setup script with a stub gh that rejects calls matching `failing`."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    calls = tmp_path / "calls"
    gh = bin_dir / "gh"
    gh.write_text(
        f'#!/bin/sh\necho "$*" >> "{calls}"\ncase "$*" in *{failing}*) exit 1 ;; esac\n'
    )
    gh.chmod(0o755)
    script = f"echo y | ./{SETUP_SCRIPT} --owner example --repo repo"
    path = f"{bin_dir}:{os.environ['PATH']}"
    result = run(project, "bash", "-c", script, PATH=path)
    return result, calls.read_text().splitlines()


def test_setup_script_api_calls(project: Path, tmp_path: Path) -> None:
    result, made = run_setup_script(project, tmp_path)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "Setup Complete" in result.stdout
    repo = "api repos/example/repo"
    assert f"{repo}/branches/master/protection --method PUT --input -" in made
    assert f"{repo}/vulnerability-alerts --method PUT" in made
    assert f"{repo}/automated-security-fixes --method PUT" in made
    permissions = [call for call in made if "actions/permissions/workflow" in call]
    assert len(permissions) == 1
    assert "default_workflow_permissions=read" in permissions[0]
    assert "can_approve_pull_request_reviews=false" in permissions[0]
    assert not any("security_and_analysis" in call for call in made)


def test_setup_script_reports_failed_security_settings(
    project: Path, tmp_path: Path
) -> None:
    result, made = run_setup_script(project, tmp_path, "vulnerability-alerts")
    assert result.returncode == 1
    assert "Setup Complete" not in result.stdout
    assert "Not configured: Dependabot alerts" in result.stdout
    assert any("actions/permissions/workflow" in call for call in made)


@pytest.mark.parametrize("template", [*TEMPLATES, "."])
def test_workflow_tools_and_tokens_are_restricted(template: str) -> None:
    for path in (ROOT / template / ".github/workflows").glob("*.yml"):
        text = path.read_text()
        assert "gitleaks-version: 'latest'" not in text, path.name
        for ref in re.findall(r"uses: taiki-e/install-action@(\S+)", text):
            assert re.fullmatch(r"[0-9a-f]{40}", ref), path.name
        workflow = yaml.safe_load(text)
        for job_id, job in workflow["jobs"].items():
            assert "permissions" in {**workflow, **job}, f"{path.name}: {job_id}"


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
    steps = [
        step
        for path in (ROOT / "rust-project/.github/workflows").glob("*.yml")
        for job in yaml.safe_load(path.read_text())["jobs"].values()
        for step in job.get("steps", [])
    ]
    script = "\n".join(step.get("run", "") for step in steps)
    commands = re.findall(r"\bcargo\s+(?:[-+]\S+\s+)*(\w+)", script)
    assert sorted(commands) == ["audit", "build", "clippy", "doc", "fmt", "test"]
    tools = [step["with"]["tool"] for step in steps if "tool" in step.get("with", {})]
    assert tools == ["cargo-audit"]


@pytest.mark.parametrize(
    ("script", "passed"),
    [("validate_customization.sh", 29), ("test_customization_e2e.sh", 17)],
)
def test_customization_scripts_run_to_the_end(script: str, passed: int) -> None:
    output = run_ok(ROOT, f"./tests/{script}")
    assert re.search(rf"Tests passed:\s+{passed}\n", output), output
    assert re.search(r"Tests failed:\s+0\n", output), output
