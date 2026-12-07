from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import build  # noqa: E402
import render_site  # noqa: E402


def _stage_repo(tmp_path: Path, *overlays: str) -> Path:
    for folder in ("products", "profiles", "claims", "evidence", "shared", "sites", "schemas", "rules", "assets"):
        shutil.copytree(REPO_ROOT / folder, tmp_path / folder)
    for overlay in overlays:
        overlay_dir = FIXTURES_DIR / overlay
        for src in overlay_dir.rglob("*"):
            if src.is_file():
                dest = tmp_path / src.relative_to(overlay_dir)
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dest)
    return tmp_path


def _set_all_draft(repo: Path) -> None:
    for folder in ("products", "profiles", "claims", "evidence", "shared"):
        for path in (repo / folder).glob("*.yaml"):
            data = yaml.safe_load(path.read_text(encoding="utf-8"))
            data["status"] = "draft"
            path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")


def test_empty_bundle_renders_no_approved_content(tmp_path: Path):
    repo = _stage_repo(tmp_path / "repo")
    _set_all_draft(repo)
    dist = tmp_path / "dist"
    build.build_bundles(repo, dist)
    site_root = render_site.render_sites(dist, REPO_ROOT / "templates", assets_dir=repo / "assets")

    assert (site_root / "index.html").is_file()
    assert (site_root / "manifest.json").is_file()
    for site_id in ("site-a", "site-b"):
        index_html = (site_root / site_id / "index.html").read_text(encoding="utf-8")
        status_html = (site_root / site_id / "status.html").read_text(encoding="utf-8")
        assert "No approved content" in index_html
        assert "No overridden fields" in status_html
        assert (site_root / f"{site_id}.json").is_file()


def test_site_b_shows_local_intro_and_site_a_does_not(tmp_path: Path):
    repo = _stage_repo(tmp_path / "repo", "valid_approved")
    site_b_cfg = yaml.safe_load((repo / "sites/site-b.yaml").read_text(encoding="utf-8"))
    expected_intro = site_b_cfg["overrides"]["pure-pt"]["local_intro"]

    dist = tmp_path / "dist"
    build.build_bundles(repo, dist)
    site_root = render_site.render_sites(dist, REPO_ROOT / "templates", assets_dir=repo / "assets")

    site_a_prod = (site_root / "site-a/pure-pt.html").read_text(encoding="utf-8")
    site_b_prod = (site_root / "site-b/pure-pt.html").read_text(encoding="utf-8")
    site_a_status = (site_root / "site-a/status.html").read_text(encoding="utf-8")
    site_b_status = (site_root / "site-b/status.html").read_text(encoding="utf-8")

    assert "Local Introduction" not in site_a_prod
    assert "No overridden fields" in site_a_status

    assert "Local Introduction" in site_b_prod
    assert expected_intro in site_b_prod
    assert "pure-pt.local_intro" in site_b_status


def test_html_escapes_script_tags_in_bundle_values(tmp_path: Path):
    repo = _stage_repo(tmp_path / "repo", "valid_approved")

    prod_path = repo / "products/pure-pt.yaml"
    prod = yaml.safe_load(prod_path.read_text(encoding="utf-8"))
    prod["summary"] = "[PLACEHOLDER: <script>alert('xss')</script> summary]"
    prod_path.write_text(yaml.safe_dump(prod, sort_keys=False), encoding="utf-8")

    site_b_path = repo / "sites/site-b.yaml"
    site_b = yaml.safe_load(site_b_path.read_text(encoding="utf-8"))
    site_b["overrides"]["pure-pt"]["local_intro"] = "[PLACEHOLDER: <script>alert('ov')</script>]"
    site_b_path.write_text(yaml.safe_dump(site_b, sort_keys=False), encoding="utf-8")

    dist = tmp_path / "dist"
    build.build_bundles(repo, dist)
    site_root = render_site.render_sites(dist, REPO_ROOT / "templates")

    html_out = (site_root / "site-b/pure-pt.html").read_text(encoding="utf-8")
    status_out = (site_root / "site-b/status.html").read_text(encoding="utf-8")

    assert "<script>" not in html_out
    assert "&lt;script&gt;alert(&#x27;xss&#x27;)&lt;/script&gt;" in html_out
    assert "&lt;script&gt;alert(&#x27;ov&#x27;)&lt;/script&gt;" in html_out
    assert "<script>" not in status_out


def test_templates_contain_no_hub_text_and_output_comes_from_bundle(tmp_path: Path):
    # Templates and CSS must contain structure and labels only, never hard-coded product text
    for tpl_path in (REPO_ROOT / "templates").iterdir():
        if tpl_path.is_file():
            raw = tpl_path.read_text(encoding="utf-8")
            assert "Pure PT" not in raw
            assert "[PLACEHOLDER" not in raw

    # Render from a bundle with custom sentinel strings and confirm every sentinel comes from the bundle
    repo = _stage_repo(tmp_path / "repo", "valid_approved")
    dist = tmp_path / "dist"
    build.build_bundles(repo, dist)

    bundle_path = dist / "site-a.json"
    bundle = json.loads(bundle_path.read_text(encoding="utf-8"))
    p = bundle["products"]["pure-pt"]
    p["name"] = "SENTINEL_NAME_TOKEN"
    p["summary"] = "SENTINEL_SUMMARY_TOKEN"
    p["description"] = "SENTINEL_DESCRIPTION_TOKEN"
    for idx, claim in enumerate(p["claims"]):
        claim["text"] = f"SENTINEL_CLAIM_TOKEN_{idx}"
    p["claims"][0]["evidence"][0]["scope"] = "SENTINEL_SCOPE_TOKEN"
    p["shared"][0]["text"] = "SENTINEL_SHARED_TOKEN"
    bundle_path.write_text(json.dumps(bundle), encoding="utf-8")

    site_root = render_site.render_sites(dist, REPO_ROOT / "templates", assets_dir=repo / "assets")
    rendered = (site_root / "site-a/pure-pt.html").read_text(encoding="utf-8")

    for token in (
        "SENTINEL_NAME_TOKEN",
        "SENTINEL_SUMMARY_TOKEN",
        "SENTINEL_DESCRIPTION_TOKEN",
        "SENTINEL_CLAIM_TOKEN_0",
        "SENTINEL_CLAIM_TOKEN_1",
        "SENTINEL_SCOPE_TOKEN",
        "SENTINEL_SHARED_TOKEN",
    ):
        assert token in rendered
    assert "Pure PT" not in rendered


def test_multi_brand_themes_and_assets_rendered(tmp_path: Path):
    repo = _stage_repo(tmp_path / "repo", "valid_approved")
    dist = tmp_path / "dist"
    build.build_bundles(repo, dist)
    site_root = render_site.render_sites(dist, REPO_ROOT / "templates", assets_dir=repo / "assets")

    assert (site_root / "styles.css").is_file()
    assert (site_root / "assets/pure-pt-hero-placeholder.svg").is_file()
    assert (site_root / "assets/pure-pt-datasheet-placeholder.txt").is_file()

    site_a_prod = (site_root / "site-a/pure-pt.html").read_text(encoding="utf-8")
    site_b_prod = (site_root / "site-b/pure-pt.html").read_text(encoding="utf-8")

    assert 'class="theme-site-a"' in site_a_prod
    assert 'class="theme-site-b"' in site_b_prod
    assert '../styles.css' in site_a_prod
    assert '../assets/pure-pt-hero-placeholder.svg' in site_a_prod
    assert '../assets/pure-pt-datasheet-placeholder.txt' in site_a_prod
