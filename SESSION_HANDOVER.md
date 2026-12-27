# Session Handoff: Issue #30 - Monthly check of pinned versions

**Date**: 2026-12-27
**Issue**: #30 - ci: check pinned versions once a month
**PR**: #31 - ci: check pinned versions once a month
**Branch**: ci/issue-30-check-pinned-versions

## ✅ Completed Work

- `check-pinned-versions.yml` runs on the first day of each month and by hand. It opens one issue listing the outdated versions, or updates that issue while it is open. It changes no versions
- `.github/scripts/check_pinned_versions.py` finds pinned Python tools, pre-commit hooks, gitleaks and actions pinned by commit, in this repository and the templates. A failed lookup fails the run
- `tests/test_pinned_versions.py` runs without network access, and fails if a version in the checked files is not recognised

## 🎯 Current Project State

**Tests**: ✅ All 185 passing
**Branch**: ✅ Clean
**CI/CD**: ✅ Passing on `master`

### Agent Validation Status

- [ ] security-validator: pending
- [ ] test-automation-qa: pending
- [ ] code-quality-analyzer: pending

## 🚀 Next Session Priorities

**Immediate Next Steps:**

1. After the merge, start `Check Pinned Versions` by hand from the Actions tab. GitHub only runs it from `master`, so issue creation has been tested with a stand-in for `gh` only
2. Update the outdated versions it lists. A local run on 2026-12-27 found pre-commit-hooks, shellcheck-py, rumdl, shfmt-py and install-action behind

**Before running the script elsewhere:**

- Do not run it in this repository: it replaces the required checks with a list that includes a test suite check this repository does not have
- Do not run it in `protonvpn-manager`: most of its required jobs are standalone, so they report `Run Pre-commit Hooks` instead of `run-pre-commit / Run Pre-commit Hooks`
- In any other existing project, compare the check names on a recent pull request with the script's list. Where they match, copy the new script, check that `secret-scan.yml` exists and that every workflow that writes declares `permissions:`, then run it

**Roadmap Context:**

- Still unpinned, so not covered by the monthly check: the major-version action tags, uv itself, the Rust stable toolchain, ShellCheck from apt, dependencies of the pinned tools, and what the templates themselves install
- GitHub turns off scheduled workflows in a public repository after 60 days without activity
- `REUSABLE_JOB_NAMES` in the test mirrors job names in `maxrantil/.github` and can drift
- Existing projects keep their old copies of the hooks and workflows until someone updates them

## 📝 Startup Prompt for Next Session

```text
Read CLAUDE.md to understand our workflow, then update the outdated pinned versions (Issue #30 done: a monthly check lists them).

**Immediate priority**: Run Check Pinned Versions by hand if no issue exists yet, then update the versions it lists (about 1 hour)
**Context**: shfmt-py and pre-commit-hooks are a major version behind, so read their release notes first
**Reference docs**: SESSION_HANDOVER.md, .github/workflows/check-pinned-versions.yml, .github/workflows/validate-templates.yml
**Ready state**: master clean, all checks passing

**Expected scope**: One pull request that updates the versions
```

## 📚 Key Reference Documents

- `.github/workflows/validate-templates.yml` - template checks and pinned versions
- `docs/GITHUB_SETUP.md` - branch protection and required checks
- `.github/scripts/check_pinned_versions.py` - what counts as a pinned version
- `tests/test_fresh_templates.py` - tests for fresh template copies and the template checks
