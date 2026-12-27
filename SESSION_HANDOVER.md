# Session Handoff: [Issue #20] - Template checks on every pull request

**Date**: 2026-12-27
**Issue**: #20 - Run template checks on every pull request
**PR**: #21 - ci: run template checks on every pull request
**Branch**: ci/issue-20-template-checks-every-pr

## ✅ Completed Work

- `Validate Templates` runs on every pull request, so its jobs can become required checks
- `tests/test_fresh_templates.py` fails if a filter is added to that trigger again, or if a job is renamed or can be skipped
- PR #19 (issue #18) was merged
- Branch protection is enabled on `master`: pull request required, six required checks, branch must be up to date, no required reviewers, conversations resolved, applies to admins. It was set directly through the GitHub API

## 🎯 Current Project State

**Tests**: ✅ All 105 passing locally
**Branch**: ✅ Clean
**CI/CD**: ✅ Passing

### Agent Validation Status

- [x] documentation-knowledge-manager: 4.7/5
- [x] code-quality-analyzer: 4.5/5, and 4.5/5 for security
- [x] test-automation-qa: 4/5; the gap it found (skipped or renamed jobs) is now tested
- No blocking issues

## 🚀 Next Session Priorities

**Immediate Next Steps:**

1. Merge the PR for issue #20 with the owner's approval
2. After the merge, add the four `Validate Templates` jobs to the required checks: `Test Fresh Template Copies`, `Validate Python Template`, `Validate Shell Template`, `Check Template Consistency`. Open pull requests must then be updated from `master`
3. Run `setup-github-protection.sh` on a real repository made from a template; tests only use a stand-in for `gh`. Do not run it here: it requires a test suite check that this repository does not have
4. In existing projects, copy the new `scripts/setup-github-protection.sh`, check that `secret-scan.yml` exists and that every workflow that writes declares `permissions:`, then run the script. It replaces the list of required checks

**Roadmap Context:**

- Some steps in `validate-templates.yml` only print a warning (missing standard workflows, missing ABOUTME headers, direct job definitions), so requiring the jobs does not enforce them
- Existing projects keep their old copies of the hooks and workflows until someone updates them
- `REUSABLE_JOB_NAMES` in the test mirrors job names in `maxrantil/.github`; a weekly run that reads the real names would catch renames

## 📝 Startup Prompt for Next Session

```text
Read CLAUDE.md to understand our workflow, then continue from Issue #20 completion (template checks run on every pull request; PR open).

**Immediate priority**: Merge the PR for Issue #20 if still open, then make its four jobs required on master (about 10 minutes)
**Context**: master is protected, but failing template tests do not stop a merge until those jobs are required
**Reference docs**: SESSION_HANDOVER.md, .github/workflows/validate-templates.yml, docs/GITHUB_SETUP.md
**Ready state**: Feature branch pushed, tests passing locally

**Expected scope**: PR merged and the four jobs required
```

## 📚 Key Reference Documents

- `.github/workflows/validate-templates.yml` - template checks
- `tests/test_fresh_templates.py` - what a fresh copy must pass
- Issue #20
