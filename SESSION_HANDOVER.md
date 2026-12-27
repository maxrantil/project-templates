# Session Handoff: Issue #27 - The Rust template is validated like the other two

**Date**: 2026-12-27
**Issue**: #27 - ci: validate the Rust template like the other two
**PR**: #28 - ci: validate the Rust template like the other two
**Branch**: ci/issue-27-validate-rust-template

## ✅ Completed Work

- `validate-templates.yml` has a `Validate Rust Template` job: YAML style, pre-commit config and shared workflow calls
- The consistency checks (workflow README, standard workflows, `@master` references, `ABOUTME` headers) cover all three templates, and `secret-scan` is now a standard workflow
- The pre-commit config check could never fail, because `pre-commit validate-config` checks nothing without a file name. It now names the file in all three jobs
- `test_template_checks_fail_on_problems` breaks each template in turn and expects the check to fail
- PR #26 (issue #25) was merged: the checks that only printed a warning now fail

## 🎯 Current Project State

**Tests**: ✅ All 163 passing
**Branch**: ✅ Clean
**CI/CD**: ✅ Passing on `master`

### Agent Validation Status

- [x] test-automation-qa: 4.3/5; the missing YAML and config cases were added afterwards
- [x] code-quality-analyzer: 4.5/5, and 4.6/5 for documentation (first 3.5 and 4.2; the config check that could never fail is fixed)
- Other agents were not run: the change adds no permissions, secrets or deployment steps

## 🚀 Next Session Priorities

**Immediate Next Steps:**

1. After PR #28 is merged, add `Validate Rust Template` to the required checks on `master`, if that has not been done. Until then a failure in that job does not block a merge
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
Read CLAUDE.md to understand our workflow, then confirm that `Validate Rust Template` is a required check on master (Issue #27 done: the Rust template is validated like the other two).

**Immediate priority**: Add the required check if it is missing, with the owner's approval (about 5 minutes), then take the newest open issue
**Context**: All three templates go through the same checks in validate-templates.yml
**Reference docs**: SESSION_HANDOVER.md, .github/workflows/validate-templates.yml, tests/test_fresh_templates.py
**Ready state**: master clean, all checks passing

**Expected scope**: One setting confirmed, then one issue and one pull request
```

## 📚 Key Reference Documents

- `.github/workflows/validate-templates.yml` - template checks and pinned versions
- `docs/GITHUB_SETUP.md` - branch protection and required checks
- `tests/test_fresh_templates.py` - tests for fresh template copies and the template checks
