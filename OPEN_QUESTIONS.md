# Open Questions & Assumptions (Phase 0)

This file records the assumptions and open decisions for the **Content Hub MVP** before scaffolding begins in Phase 1.

**Pilot operating mode:** Solo owner (`@simonn8`, no collaborators) using what is supported on the current GitHub Free plan.

**Status:** **CHECKPOINT 0 Confirmed** — Repository made **public** (**Option A** selected; strictly placeholder content only).

---

## Assumptions and Decisions

| # | Question | Agreed default (solo, public repo on GitHub Free) | Verified / Status | Decision |
|---|---|---|---|---|
| 1 | Git host | GitHub (`simonn8/CMS_Website_AI`). | Verified: repo exists on GitHub with default branch `main`. | Confirmed |
| 2 | Is the repository private, and is the Pages site public? | **Option A selected:** Repository is **public**, and GitHub Pages will be public. **Hard rule:** Strictly `[PLACEHOLDER: ...]` content only — no real, unreleased, or confidential content until hosting/access control is decided in a future phase. | Verified via GitHub API: `visibility: "public"`, `private: false`, `has_pages: false` (Pages to be enabled at Checkpoint 2). | Confirmed (Option A) |
| 3 | How are bundles delivered? | Static JSON bundles and static HTML demo sites (`site-a`, `site-b`) deployed to GitHub Pages by GitHub Actions, plus downloadable `dist/` workflow artifacts on pull requests. No tokens in the MVP. | Supported on public repo (GitHub Free). | Confirmed |
| 4 | Sync model | Rebuild and redeploy on every merge to `main`. No polling, no webhooks. | Default approved. | Confirmed |
| 5 | Languages and markets | One locale (`en`). `site-a` and `site-b` use different `market` values to test allowed overrides (`local_intro`). | Default approved. | Confirmed |
| 6 | Version policy | Sites always show "latest approved". No per-site version pinning in the MVP. | Default approved. | Confirmed |
| 7 | Large files | None in the MVP. Assets are small placeholder files stored directly in Git (no Git LFS). | Default approved. | Confirmed |
| 8 | Language for scripts | Python 3.11+ (cloud environment verified with Python 3.12.16, `pyyaml`, `jsonschema`, `pytest`). | Verified locally. | Confirmed |
| 9 | Who owns R&D, marketing, and legal review? | **Solo pilot (no collaborators):** `@simonn8` fills every role (R&D, marketing, legal, and hub owner). `.github/CODEOWNERS` documents the future role boundaries using `@simonn8` as placeholder owner so the structure is ready when collaborators join later. | Updated for solo mode (no collaborators). | Confirmed |
| 10 | Does the repository plan support branch protection and required reviews? | **Verified available now that the repo is public** (`GET /rulesets` returned `HTTP 200 []`). Branch protection can enforce PR-only merges and required CI status checks on `main`. Because this is a **solo pilot without collaborators**, required approving reviews must remain `0` (GitHub blocks self-approval by the PR author). | Verified via GitHub API on public repo (`rulesets` returns `200`). To be configured by human at Checkpoint 2. | Confirmed (solo mode: CI required, 0 approvals) |

---

## Ongoing Open Items (Deferred Beyond Phase 0)

- **Hosting and access control for real content:** Before any real, unreleased, or confidential product data is ever entered, decide on private hosting / access control (e.g., GitHub Enterprise Cloud Pages access control or external authenticated hosting).
- **Phase 8 pilot test note (solo mode):** The "Open a pull request without code owner approval -> Merge blocked" pilot test cannot be enforced with a single solo owner because GitHub does not allow self-approval; it will be recorded accordingly in `docs/pilot-results.md`.
- **Phase 2 schema note (`evidence.status`):** The Phase 2 field list did not explicitly list `status` on `evidence`, while Phase 3 checks that evidence is not `withdrawn` and Phase 4 includes only `approved` evidence. Included `status` as a required field on `evidence` for consistency — confirm at **CHECKPOINT 1**.
