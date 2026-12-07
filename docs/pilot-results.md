# Pilot Test Results (Phase 8)

**Repository:** `simonn8/CMS_Website_AI` (public, solo owner `@simonn8`, GitHub Free plan)  
**GitHub Pages URL:** `https://simonn8.github.io/CMS_Website_AI/` (`build_type: "workflow"`, `status: "built"`)  
**Date verified:** 2026-12-07

---

## CI & Deployment Verification Summary

| Check | GitHub Run / PR | Result | Notes |
|---|---|---|---|
| Valid PR build + artifact upload | PR #4 / Run `47835959130` | **Passed** | `pytest` (23/23), `validate.py`, `build.py`, `render_site.py`, `content-hub-dist` artifact (6,041 bytes), and bundle diff summary all succeeded; `deploy` skipped on PR. |
| Merge to `main` -> GitHub Pages deploy | Push to `main` / Run `47836170491` | **Passed** | `validate-and-build` and `deploy` (`actions/deploy-pages@v4`) succeeded; Pages reports `status: "built"`. |
| Broken PR (missing claim ID) | Temp Draft PR #5 / Run `47836455853` | **Passed (failed CI as expected)** | `validate-and-build` failed at `Run pytest` (`missing claim reference 'nonexistent-pilot-claim'`), `deploy` skipped; temporary PR #5 closed and branch deleted. |

---

## Phase 8 Pilot Test Matrix

> **Note on human-only actions:** Per the non-negotiable working rules (`docs/claude-instructions.md`), the agent does not set content `status` to `approved` or merge pull requests into `main`. All content/build/render transitions below were verified end-to-end locally in isolated temporary copies of the repository (using the exact `validate.py`, `build.py`, and `render_site.py` pipeline) and via `pytest`. The three live-merge rows remain marked **Pending human live merge on `main`** until `@simonn8` approves and merges those content PRs on GitHub.

| # | Pilot Test | Expected Result | Local End-to-End / `pytest` | GitHub CI / Live Pages | Notes / Observed Evidence |
|---|---|---|---|---|---|
| 1 | Set Pure PT and its parts to `approved`, merge | Both demo sites show the same approved text | **Passed** | **Pending human merge** | Local isolated run built `site-a` (`6f8c87cc7d9d...`) and `site-b` (`cec439b0d4bc...`) with identical approved Pure PT summary, description, claims, evidence scopes, and shared text. Live `main` currently keeps Pure PT in `draft` (Pages renders `"No approved content"`). |
| 2 | Edit one claim through a pull request, merge | Both sites show the change after deploy finishes | **Passed** | **Pending human merge** | Local isolated run edited `pure-pt-single-polymer.yaml`; both `site-a` (`e2f6b158584b...`) and `site-b` (`9f7dd22133c0...`) hashes changed and both rendered pages displayed the updated text. |
| 3 | Site B sets a `local_intro` | Only site B shows it; `status.html` lists the override | **Passed** | **Pending human merge** | Verified in `test_render_site.py` and isolated pilot run: `site-b/pure-pt.html` displays `[PLACEHOLDER: market-b local introduction for Pure PT]` and `site-b/status.html` lists `pure-pt.local_intro`; `site-a/pure-pt.html` has no local intro and `site-a/status.html` shows `"No overridden fields"`. |
| 4 | Add an avoid-list term to an approved claim | Pull request check fails | **Passed** | **Covered by CI `pytest` (`broken_05_avoid_term`)** | Local run + `test_check_05_avoid_list_term_fails` failed with `avoid-list term 'revolutionary'` / `'world-class'`. |
| 5 | Approve a claim with no evidence | Pull request check fails | **Passed** | **Covered by CI `pytest` (`broken_03a_approved_claim_no_evidence`)** | Local run + `test_check_03a_approved_claim_no_evidence_fails` failed with `approved claim must list at least one evidence ID`. |
| 6 | Add a restricted term to a claim with no evidence | Pull request check fails | **Passed** | **Covered by CI `pytest` (`broken_06_restricted_term_disallowed_evidence`)** | Local run failed with `restricted term 'recyclable' requires approved linked evidence of an allowed type (data_analysis, field_validation, lab_test)`; `test_validate.py` also verifies disallowed `player_feedback` evidence fails. |
| 7 | Mark a claim `withdrawn`, merge | Claim disappears from both sites | **Passed** | **Pending human merge** | Local run verified two layers: (a) validator blocks a `withdrawn` claim while still referenced by an approved product, (b) builder excludes `withdrawn` claims even if validation is bypassed, and (c) detaching the withdrawn claim causes it to disappear from both `site-a` and `site-b`. |
| 8 | Reference a missing claim ID | Pull request check fails | **Passed** | **Passed (Run `47836455853`, PR #5)** | Verified both locally (`missing claim reference 'nonexistent-pilot-claim'`) and live on GitHub Actions PR #5 (failed CI as expected; `deploy` skipped). |
| 9 | Push directly to `main` | Blocked (only if branch protection is configured) | **Not applicable locally** | **Not configured on GitHub (`404`)** | `GET /repos/simonn8/CMS_Website_AI/branches/main/protection` returned `404 Branch not protected` (and `rulesets` returned `[]`). Note: direct pushes to `main` from the agent environment are blocked by the GitHub proxy (`HTTP 403`), and branch protection is available to enable manually on this public repo in **Settings -> Branches / Rules**. |
| 10 | Open a pull request without code owner approval | Merge blocked (requires collaborators + branch protection) | **Not testable (solo mode)** | **Not enforceable in solo mode** | Repository has a single owner (`@simonn8`, no collaborators). GitHub does not allow a PR author to approve their own PR, so required approving reviews must stay `0` during the solo pilot. `.github/CODEOWNERS` is in place for when collaborators join. |

---

## Not Tested in the MVP (Out of Scope)

The following items are explicitly **not tested** in this GitHub-only MVP and remain for later phases if the pilot succeeds:

- **WordPress rendering** (connector plugin, shortcodes, Gutenberg blocks, WP admin status panel)
- **Offline cache behaviour** (last-good-copy fallback on consuming sites)
- **Bundle corruption in transit** (client-side SHA-256 hash verification in a consuming connector)
- **Webhook delivery** (push notifications, tokens, refresh interval scheduling)
- **Access control on the hosted bundles** (currently public GitHub Pages with placeholder content only)

---

## CHECKPOINT 3 — Human Review Before Real Content

Before entering any real Pure PT content or connecting any real site:

1. Review the verified results above and optionally run the live human-approval smoke loop on `main` (set Pure PT + its parts to `approved` in a PR, merge, confirm `https://simonn8.github.io/CMS_Website_AI/site-a/` and `/site-b/` both render Pure PT with Site B's `local_intro`, then revert or test a claim edit/withdrawal).
2. Enable branch protection on `main` (**Settings -> Branches** or **Rulesets**: require pull requests, require `validate-and-build` status check, block direct pushes; keep required approvals at `0` while solo).
3. Decide hosting and access control (Open Question 2 in `OPEN_QUESTIONS.md`) before any real, unreleased, or confidential product data is ever committed.
