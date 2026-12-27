# Session Handoff: Protection scripts tried on real repositories

**Date**: 2026-12-27
**Issue**: None open; #25 and #27 are closed
**PR**: #29 - docs: update session handover after the script trials
**Branch**: docs/handover-after-script-trials

## ✅ Completed Work

- PR #28 (issue #27) was merged: the Rust template goes through the same checks as the other two. `Validate Rust Template` is a required check on `master`, which makes eleven
- `setup-github-protection.sh` from the Python and Rust templates was run on real public repositories made from them, as was done earlier for the shell template. Both exited 0 and applied every setting, GitHub refused a direct push to `master`, and all required checks passed on a test pull request (7 for Python, 11 for Rust). The repositories have been deleted
- The first push to a new project no longer fails `Protect Master Branch`. This was fixed in the shared workflow (`maxrantil/.github` PR #56), so nothing changed in the templates

## 🎯 Current Project State

**Tests**: ✅ All 163 passing when PR #28 was merged; only this file has changed since
**Branch**: ✅ Clean
**CI/CD**: ✅ Passing on `master`

### Agent Validation Status

- [x] documentation-knowledge-manager: 4.7/5
- Other agents were not run: the change is this one Markdown file

## 🚀 Next Session Priorities

**Immediate Next Steps:**

1. Decide how the pinned tool versions are kept up to date; nothing updates them now (needs an issue first). Dependabot cannot update versions written in `run:` lines, which is where most of them are

**Before running the script elsewhere:**

- Do not run it in this repository: it replaces the required checks with a list that includes a test suite check this repository does not have
- Do not run it in `protonvpn-manager`: most of its required jobs are standalone, so they report `Run Pre-commit Hooks` instead of `run-pre-commit / Run Pre-commit Hooks`
- In any other existing project, compare the check names on a recent pull request with the script's list. Where they match, copy the new script, check that `secret-scan.yml` exists and that every workflow that writes declares `permissions:`, then run it

**Roadmap Context:**

- Still unpinned: the major-version action tags, uv itself, the Rust stable toolchain, ShellCheck from apt, dependencies of the pinned tools, and what the templates themselves install
- `REUSABLE_JOB_NAMES` in the test mirrors job names in `maxrantil/.github` and can drift
- Existing projects keep their old copies of the hooks and workflows until someone updates them

## 📝 Startup Prompt for Next Session

```text
Read CLAUDE.md to understand our workflow, then propose how to keep the pinned tool versions up to date (no issue is in progress; the protection scripts of all three templates work on real repositories).

**Immediate priority**: Open an issue with a proposal, for example a scheduled check (about 1 hour), unless there is a newer issue
**Context**: All three templates go through the same checks, and master is protected with eleven required checks
**Reference docs**: SESSION_HANDOVER.md, .github/workflows/validate-templates.yml, docs/GITHUB_SETUP.md
**Ready state**: master clean, all checks passing

**Expected scope**: One issue and one pull request
```

## 📚 Key Reference Documents

- `.github/workflows/validate-templates.yml` - template checks and pinned versions
- `docs/GITHUB_SETUP.md` - branch protection and required checks
- `tests/test_fresh_templates.py` - tests for fresh template copies and the template checks
