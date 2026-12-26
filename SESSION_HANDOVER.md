# Session Handoff: [Issue #16] - Fresh template copies pass their own checks

**Date**: 2026-12-26
**Issue**: #16 - Freshly copied templates fail their own checks
**Branch**: fix/issue-16-fresh-template-checks

## ✅ Completed Work

- Added `tests/test_fresh_templates.py`, which copies each template and runs its checks (19 of 24 tests failed before the fixes)
- Added a `Test Fresh Template Copies` job to `validate-templates.yml`, which now also triggers on `rust-project/`, `tests/` and `README.md`
- Python: dev dependencies moved to `[dependency-groups]` so `uv sync` installs pytest; valid placeholder email
- Rust: placeholder test replaced with one that passes clippy
- Shell: `setup-github-protection.sh` passes ShellCheck and shfmt (all three copies)
- All: `pre-commit install` sets up the `commit-msg` hook; the attribution hook checks added lines only and allows links to `CLAUDE.md`
- Branch protection: required checks use the real check names; default reviewers changed from 1 to 0
- README copy commands include dotfiles

## 🎯 Current Project State

**Tests**: ✅ All passing locally
**CI/CD**: See the draft PR for issue #16

### Agent Validation Status

- [ ] Not run yet. Required before the PR is marked ready (CLAUDE.md Section 2.3)

## 🚀 Next Session Priorities

1. Run validation and mark the PR ready
2. In `maxrantil/.github`: pass the PR title and commit message through `env:` in `pr-title-check-reusable.yml` and `protect-master-reusable.yml` (script injection)
3. Rust CI speed (duplicate clippy/fmt, `cargo-audit` built from source) and removal of leftover root files

**Known gaps:**

- `REUSABLE_JOB_NAMES` in the new test mirrors job names in `maxrantil/.github`; update both together
- `tests/validate_customization.sh` and `tests/test_customization_e2e.sh` exit after the first check (`((X++))` under `set -e`)
- `rust-project/.gitignore` excludes dated handoff files that CI accepts
- The setup script gives Actions write access that the workflows do not need

## 📝 Startup Prompt for Next Session

```text
Read CLAUDE.md to understand our workflow, then finish the PR for Issue #16 (fresh template copies pass their own checks).

**Immediate priority**: Run validation on the draft PR and mark it ready
**Context**: All six broken items are fixed and covered by tests/test_fresh_templates.py
**Reference docs**: SESSION_HANDOVER.md, Issue #16
**Ready state**: Feature branch pushed, tests passing locally

**Expected scope**: Merge the PR, then fix the script injection in maxrantil/.github
```
