# Session Handoff: Issue #25 - Template checks that only warned now fail

**Date**: 2026-12-27
**Issue**: #25 - ci: make the warning-only template checks fail
**PR**: #26 - ci: make the warning-only template checks fail
**Branch**: ci/issue-25-failing-template-checks

## ✅ Completed Work

- In `validate-templates.yml`, three kinds of check now fail their job instead of printing a warning: a workflow that defines its job directly instead of calling the shared one, a missing standard workflow, and a missing `ABOUTME` header
- `secret-scan.yml` had no `ABOUTME` header in the three templates and in this repository; it was added
- `test_template_checks_fail_on_problems` runs those steps on a copy of the templates, first unchanged and then with one problem added

## 🎯 Current Project State

**Tests**: ✅ All 142 passing
**Branch**: ✅ Clean
**CI/CD**: ✅ Passing on `master`

### Agent Validation Status

- [x] test-automation-qa: 4.5/5; both suggested test improvements were added
- [x] code-quality-analyzer: 4.6/5, and 4.6/5 for documentation
- Other agents were not run: the change adds no permissions, secrets or deployment steps

## 🚀 Next Session Priorities

**Immediate Next Steps:**

1. Extend the Python and Shell checks in `validate-templates.yml` to `rust-project`: none of them run there, although it already follows the same rules (needs an issue first). `secret-scan.yml` is also missing from the list of standard workflows
2. The Python and Rust versions of `setup-github-protection.sh` have only run against a stand-in for `gh`. Check the result the first time each one is used on a real repository

**Before running the script elsewhere:**

- Do not run it in this repository: it replaces the required checks with a list that includes a test suite check this repository does not have
- Do not run it in `protonvpn-manager`: most of its required jobs are standalone, so they report `Run Pre-commit Hooks` instead of `run-pre-commit / Run Pre-commit Hooks`
- In any other existing project, compare the check names on a recent pull request with the script's list. Where they match, copy the new script, check that `secret-scan.yml` exists and that every workflow that writes declares `permissions:`, then run it

**Roadmap Context:**

- The pinned versions are not updated automatically
- Still unpinned: the major-version action tags, uv itself, the Rust stable toolchain, ShellCheck from apt, dependencies of the pinned tools, and what the templates themselves install
- `REUSABLE_JOB_NAMES` in the test mirrors job names in `maxrantil/.github` and can drift
- Existing projects keep their old copies of the hooks and workflows until someone updates them

## 📝 Startup Prompt for Next Session

```text
Read CLAUDE.md to understand our workflow, then extend the consistency checks in validate-templates.yml to rust-project (Issue #25 done: the warning-only checks now fail).

**Immediate priority**: Open an issue for the missing Rust checks and add them (about 1 hour), unless there is a newer issue
**Context**: master is protected with ten required checks, and every check in validate-templates.yml can now fail its job
**Reference docs**: SESSION_HANDOVER.md, .github/workflows/validate-templates.yml, tests/test_fresh_templates.py
**Ready state**: master clean, all checks passing

**Expected scope**: One issue and one pull request
```

## 📚 Key Reference Documents

- `.github/workflows/validate-templates.yml` - template checks and pinned versions
- `docs/GITHUB_SETUP.md` - branch protection and required checks
- `tests/test_fresh_templates.py` - tests for fresh template copies and the template checks
