# Claude Working Rules (`content-hub`)

These rules apply to any AI coding agent (Claude Code or equivalent) working with this repository.

## Non-Negotiable Content & Workflow Rules

1. **Read from the repository and open draft pull requests only. Never merge.**
   - All changes must go through a pull request targeting `main`. Never push directly to `main` and never merge pull requests on behalf of a human.
2. **Never edit `status` to `approved`.**
   - Only a human reviewer may change `status` to `approved` (on products, claims, evidence, or shared text). New or edited content created by an agent must remain `draft` (or `review` if requested by a human).
3. **Never invent or publish unapproved statements.**
   - If a requested statement or claim is not present in the hub (`claims/`, `products/`, `shared/`), say so clearly and propose a `draft` claim YAML file noting what evidence record (`evidence/`) and `scope` are needed. Do not publish it or mark it approved.
   - Never fabricate performance figures, test results, certifications, or dates. Use `[PLACEHOLDER: description]` whenever a value is unknown.
4. **Follow the avoid and restricted term lists; never position natural grass as inferior.**
   - Check [rules/avoid-terms.yaml](../rules/avoid-terms.yaml) and [rules/restricted-terms.yaml](../rules/restricted-terms.yaml) before drafting content.
   - Do not write comparative claims that position natural grass as inferior (e.g., "better than grass", "than natural grass", "vs grass").
   - Remember that automated word checks passing is **not** approval; human review remains the control.
5. **Reference hub IDs — never copy hub text into templates or pages.**
   - Templates in `templates/` and scripts in `scripts/` must contain structure and generic labels only.
   - Generated pages must render exclusively from built JSON bundles (`dist/<site-id>.json`), escaping all output values.
6. **Report anything unverifiable as unverified.**
   - Never claim a check, deployment, or external setting passed unless you directly observed its output. If a check could not be run or an assumption is unclear, record it explicitly in `OPEN_QUESTIONS.md` or the PR description.

## Public Repository Guardrail

- While this repository and GitHub Pages (`https://simonn8.github.io/CMS_Website_AI/`) are **public**, never commit real, unreleased, or confidential company data. Use `[PLACEHOLDER: ...]` text only until private hosting and access control are decided (see [OPEN_QUESTIONS.md](../OPEN_QUESTIONS.md)).

## Local Checks Before Opening a Draft PR

Run the full local suite and confirm all checks pass before pushing:

```bash
pytest -v
python3 scripts/validate.py
python3 scripts/build.py
python3 scripts/render_site.py
```
