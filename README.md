# Content Hub MVP

Single source of truth for product content ("write once, approve once, publish to many sites"). Changes go through pull requests and generate deterministic per-site JSON bundles plus static HTML demo sites (`site-a`, `site-b`) on GitHub Pages.

> **Placeholder content only:** While this repository and GitHub Pages are public, do not commit real, unreleased, or confidential product facts, test results, certifications, or dates. Use `[PLACEHOLDER: description]` everywhere.

## Folder Map

| Path | Purpose |
|---|---|
| `products/` | One YAML file per product |
| `claims/` | One YAML file per product claim |
| `evidence/` | One YAML file per test, validation, or data set (with required `scope`) |
| `shared/` | Reusable text (warranty, certifications) |
| `assets/` | Small placeholder images and datasheets |
| `sites/` | One YAML file per consuming site (allowlist + allowed overrides) |
| `schemas/` | JSON Schemas (`*.schema.json`) for every content type |
| `rules/` | Term lists (`avoid-terms.yaml`, `restricted-terms.yaml`) editable via PR |
| `scripts/` | Python 3.11+ scripts (`validate.py`, `build.py`, `render_site.py`, `requirements.txt`) |
| `templates/` | HTML structure only (never hub text) |
| `tests/` | `pytest` suites and broken content fixtures (`tests/fixtures/`) |
| `dist/` | Build output (git-ignored) |
| `docs/` | Agent working rules and pilot test results |
| `.github/` | `CODEOWNERS`, PR template, and CI/Pages workflow |

## Adding Content

1. **Product:** Add `products/<product-id>.yaml` matching `schemas/product.schema.json` with `status: draft`, referencing existing claim, shared, and asset IDs/paths.
2. **Claim:** Add `claims/<claim-id>.yaml` matching `schemas/claim.schema.json` with `status: draft`, linking evidence IDs from `evidence/` before approval.
3. **Site:** Add `sites/<site-id>.yaml` matching `schemas/site.schema.json`, listing allowed product IDs in `products` and only schema-allowed keys (`local_intro`) in `overrides.<product-id>`.

## Local Validation & Build

```bash
python3 -m pip install -r scripts/requirements.txt
pytest
python3 scripts/validate.py
python3 scripts/build.py
python3 scripts/render_site.py
```

### Dependencies (`scripts/requirements.txt`)

- `pyyaml`: parse YAML content and rule files (not in the Python standard library).
- `jsonschema`: validate YAML records against JSON Schemas in `schemas/`.
- `pytest`: run validator, builder, and renderer unit tests and fixture checks.

HTML rendering (`scripts/render_site.py`) uses only the Python standard library (`string.Template`, `html.escape`).

## Approval Workflow & Limits of Term Checks

- **No direct commits to `main`:** Every change goes through a pull request. Only content with `status: approved` reaches bundles or demo sites.
- **Human approval:** Humans supply and approve content. For the solo pilot, `@simonn8` fills all review roles; `.github/CODEOWNERS` documents future R&D, marketing, legal, and hub-owner boundaries.
- **Limits of automated term checks:** The avoid-term, restricted-term, and comparative-language checks in `scripts/validate.py` are word/phrase checks only. They cannot judge meaning, context, accuracy, or tone. **A passing check is never approval** — human review remains the control.

## Manual Steps for a Human

The agent cannot change repository settings without admin rights. Complete these once on GitHub:

- **GitHub Pages:** In **Settings -> Pages -> Build and deployment**, set **Source** to **GitHub Actions** (switch away from `Deploy from a branch /docs` if previously enabled).
- **Branch protection (`main`):** Protect `main` to require pull requests, require the `validate-and-build` status check to pass, and block direct pushes.
  - **Solo pilot (no collaborators):** Keep required approving reviews at `0` (GitHub blocks self-approval by the PR author).
  - **With collaborators later:** Enable required approving reviews (`1+`) and require review from Code Owners (`.github/CODEOWNERS`).
