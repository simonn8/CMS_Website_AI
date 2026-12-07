from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import build  # noqa: E402
import render_site  # noqa: E402
import validate  # noqa: E402


def _stage_repo(tmp_path: Path) -> Path:
    for folder in ("products", "profiles", "claims", "evidence", "shared", "sites", "schemas", "rules", "assets"):
        shutil.copytree(REPO_ROOT / folder, tmp_path / folder)
    return tmp_path


def test_cv_website_profile_validates_builds_and_renders(tmp_path: Path):
    repo = _stage_repo(tmp_path / "repo")
    res = validate.validate_repo(repo)
    assert res.ok, f"Unexpected errors: {res.errors}"

    dist = tmp_path / "dist"
    manifest = build.build_bundles(repo, dist)
    cv_entry = next(b for b in manifest["bundles"] if b["site"] == "cv-website")
    assert cv_entry["profile_count"] == 1

    bundle = json.loads((dist / "cv-website.json").read_text(encoding="utf-8"))
    assert "simon-nachtergaele" in bundle["profiles"]
    assert bundle["profiles"]["simon-nachtergaele"]["name"] == "Simon Nachtergaele"

    site_root = render_site.render_sites(dist, REPO_ROOT / "templates", assets_dir=repo / "assets")
    html_out = (site_root / "cv-website/simon-nachtergaele.html").read_text(encoding="utf-8")
    assert 'class="theme-cv-website"' in html_out
    assert "Simon Nachtergaele" in html_out
    assert "Sports &amp; Leisure Group NV" in html_out


def test_draft_profile_excluded_from_bundle(tmp_path: Path):
    repo = _stage_repo(tmp_path / "repo")
    prof_path = repo / "profiles/simon-nachtergaele.yaml"
    data = yaml.safe_load(prof_path.read_text(encoding="utf-8"))
    data["status"] = "draft"
    prof_path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")

    dist = tmp_path / "dist"
    build.build_bundles(repo, dist)
    bundle = json.loads((dist / "cv-website.json").read_text(encoding="utf-8"))
    assert bundle["profiles"] == {}


def test_profile_override_allowed_and_disallowed(tmp_path: Path):
    repo = _stage_repo(tmp_path / "repo")
    site_path = repo / "sites/cv-website.yaml"
    site_data = yaml.safe_load(site_path.read_text(encoding="utf-8"))

    # Allowed override: hero_lead
    site_data["overrides"] = {"simon-nachtergaele": {"hero_lead": "Custom portfolio lead override."}}
    site_path.write_text(yaml.safe_dump(site_data, sort_keys=False), encoding="utf-8")
    assert validate.validate_repo(repo).ok

    dist = tmp_path / "dist"
    build.build_bundles(repo, dist)
    site_root = render_site.render_sites(dist, REPO_ROOT / "templates", assets_dir=repo / "assets")
    assert "Custom portfolio lead override." in (site_root / "cv-website/simon-nachtergaele.html").read_text(encoding="utf-8")
    assert "simon-nachtergaele.hero_lead" in (site_root / "cv-website/status.html").read_text(encoding="utf-8")

    # Disallowed override: name
    site_data["overrides"] = {"simon-nachtergaele": {"name": "Disallowed Name Override"}}
    site_path.write_text(yaml.safe_dump(site_data, sort_keys=False), encoding="utf-8")
    res = validate.validate_repo(repo)
    assert not res.ok
    assert any("override field 'name' for profile 'simon-nachtergaele'" in e for e in res.errors)


def test_profile_template_contains_no_personal_text_and_escapes_script(tmp_path: Path):
    tpl = (REPO_ROOT / "templates/profile.html").read_text(encoding="utf-8")
    assert "Simon" not in tpl
    assert "Ongehoord" not in tpl

    repo = _stage_repo(tmp_path / "repo")
    prof_path = repo / "profiles/simon-nachtergaele.yaml"
    data = yaml.safe_load(prof_path.read_text(encoding="utf-8"))
    data["contact_note"] = "<script>alert('cv-xss')</script>"
    prof_path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")

    dist = tmp_path / "dist"
    build.build_bundles(repo, dist)
    site_root = render_site.render_sites(dist, REPO_ROOT / "templates", assets_dir=repo / "assets")
    html_out = (site_root / "cv-website/simon-nachtergaele.html").read_text(encoding="utf-8")
    assert "<script>" not in html_out
    assert "&lt;script&gt;alert(&#x27;cv-xss&#x27;)&lt;/script&gt;" in html_out
