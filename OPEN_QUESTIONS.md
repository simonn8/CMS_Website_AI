# Open Questions & Assumptions (Phase 0)

This file records the assumptions and open decisions for the **Content Hub MVP** before scaffolding begins in Phase 1.

**Pilot operating mode requested:** Solo owner (`@simonn8`, no collaborators) using what is supported on the current GitHub plan.

**Status:** Waiting for human review and approval at **CHECKPOINT 0**.

---

## Assumptions to Confirm

| # | Question | Proposed default (solo, current GitHub plan) | Verified / Status | Decision |
|---|---|---|---|---|
| 1 | Git host | GitHub (`simonn8/CMS_Website_AI`). | Verified: repo exists on GitHub with default branch `main`. | Pending |
| 2 | Is the repository private, and is the Pages site public? | **Placeholder content only** until hosting/access control is decided. Currently the repository is **private**, and on the current GitHub Free plan private repos do not support branch protection (verified below) and GitHub Pages on private repos typically requires GitHub Pro/Team/Enterprise (unverified in UI — see note below). Choose **Option A**: switch repo to **public** (placeholder content only) to enable GitHub Pages + CI branch protection on the Free plan, **or Option B**: keep repo **private** and skip GitHub Pages (use GitHub Actions artifacts + local HTML preview only). | Verified: repo is currently `private`, `has_pages: false`. Private-repo GitHub Pages availability on this account has not been verified in GitHub Settings. | Pending (choose Option A or B) |
| 3 | How are bundles delivered? | **If Option A (public repo):** Static JSON bundles and static HTML demo sites deployed to GitHub Pages by GitHub Actions (no tokens in the MVP). **If Option B (private repo without Pages):** Generated `dist/` JSON bundles and static HTML uploaded as GitHub Actions workflow artifacts and built locally. | Depends on Question 2. | Pending |
| 4 | Sync model | Rebuild and redeploy (or publish workflow artifacts) on every merge to `main`. No polling, no webhooks. | Default proposed. | Pending |
| 5 | Languages and markets | One locale (`en`). `site-a` and `site-b` use different `market` values to test allowed overrides (`local_intro`). | Default proposed. | Pending |
| 6 | Version policy | Sites always show "latest approved". No per-site version pinning in the MVP. | Default proposed. | Pending |
| 7 | Large files | None in the MVP. Assets are small placeholder files stored directly in Git (no Git LFS). | Default proposed. | Pending |
| 8 | Language for scripts | Python 3.11+ (cloud environment verified with Python 3.12.16, `pyyaml`, `jsonschema`, `pytest`). | Verified locally. | Pending |
| 9 | Who owns R&D, marketing, and legal review? | **Solo pilot (no collaborators):** `@simonn8` fills every role (R&D, marketing, legal, and hub owner). `.github/CODEOWNERS` will document the future role boundaries using `@simonn8` as placeholder owner so the structure is ready when collaborators join later. | Updated for solo mode (no collaborators). | Pending |
| 10 | Does the repository plan support branch protection and required reviews? | **Verified: No while private on the current plan.** GitHub API returned `HTTP 403: Upgrade to GitHub Pro or make this repository public to enable this feature` for both branch protection and rulesets. **If made public (Option A):** branch protection with PR-only merges and required CI status checks is available on the Free plan, **but required approving reviews must remain `0`** because GitHub does not allow a solo author to approve their own pull requests. **If kept private (Option B):** PR-only workflow is followed by convention (and enforced by agent rules), not by GitHub server-side rules. | Verified via GitHub API (`branches/main/protection` and `rulesets` returned `403`). | Pending |

---

## Key Compatibility Notes for Solo Mode on the Current GitHub Plan

1. **No collaborators means no enforced peer approval:** Even if branch protection is enabled on a public repository, setting "Require a pull request before merging -> Require approvals >= 1" would block `@simonn8` from merging their own PRs. For the solo pilot, the workflow relies on:
   - Opening pull requests for all changes (no direct commits to `main`),
   - Passing automated CI checks (`pytest`, `validate.py`, `build.py`, `render_site.py`), and
   - Manual self-review against `.github/pull_request_template.md` before merging.
2. **Private vs. public trade-off on GitHub Free:**
   - **Option A (Public repo, placeholder content only):** Enables the full MVP plan on GitHub Free — live `site-a` and `site-b` demo sites on GitHub Pages plus optional branch protection (required CI checks). Strictly requires placeholder content only (`[PLACEHOLDER: ...]`) with zero confidential, unreleased, or real company data.
   - **Option B (Private repo, no GitHub Pages):** Keeps the repo private on GitHub Free without upgrading to GitHub Pro. Phases 1–5 and CI validation/build/artifact upload still work identically, while GitHub Pages deployment (Phase 6 deploy step) and server-side branch protection are deferred until the repo is made public or upgraded to GitHub Pro.
3. **Phase 8 pilot tests affected by solo / Free-plan limits:** The two branch-protection pilot tests ("Push directly to `main` -> Blocked" and "Open a pull request without code owner approval -> Merge blocked") will be recorded as **not enforceable / not tested** in `docs/pilot-results.md` under solo mode on the current plan (unless the repo is made public for the direct-push check).

---

## CHECKPOINT 0 — Human Confirmation Needed

Before Phase 1 begins, please confirm:

1. **Defaults 1, 4, 5, 6, 7, 8, and 9** — approve as written, or specify changes.
2. **Questions 2, 3, and 10 (Private vs. Public on current GitHub plan)** — choose **Option A** (make repository public with strictly placeholder content so GitHub Pages and CI branch protection work on GitHub Free) or **Option B** (keep repository private and run the MVP without GitHub Pages / branch protection, using Actions artifacts and local HTML previews instead).
