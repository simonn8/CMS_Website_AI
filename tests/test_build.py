from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import build  # noqa: E402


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


def test_draft_pilot_produces_empty_product_bundles(tmp_path: Path):
    repo = _stage_repo(tmp_path / "repo")
    _set_all_draft(repo)
    dist = tmp_path / "dist"
    manifest = build.build_bundles(repo, dist)
    assert len(manifest["bundles"]) >= 2
    for entry in manifest["bundles"]:
        bundle = json.loads((dist / entry["file"]).read_text(encoding="utf-8"))
        assert bundle["products"] == {}
        assert entry["product_count"] == 0
        assert entry["content_hash"] == bundle["content_hash"]


def test_approved_fixture_appears_in_both_bundles_with_site_b_override(tmp_path: Path):
    repo = _stage_repo(tmp_path / "repo", "valid_approved")
    site_b_cfg = yaml.safe_load((repo / "sites/site-b.yaml").read_text(encoding="utf-8"))
    expected_intro = site_b_cfg["overrides"]["pure-pt"]["local_intro"]

    dist = tmp_path / "dist"
    manifest = build.build_bundles(repo, dist)
    site_ids = {b["site"] for b in manifest["bundles"]}
    assert {"site-a", "site-b"}.issubset(site_ids)

    site_a = json.loads((dist / "site-a.json").read_text(encoding="utf-8"))
    site_b = json.loads((dist / "site-b.json").read_text(encoding="utf-8"))

    assert "pure-pt" in site_a["products"]
    assert "pure-pt" in site_b["products"]
    assert site_a["products"]["pure-pt"]["overrides"] == {}
    assert site_b["products"]["pure-pt"]["overrides"] == {
        "local_intro": {
            "value": expected_intro,
            "overridden": True,
        }
    }
    assert site_a["bundle_version"] == "local"
    assert len(site_a["products"]["pure-pt"]["claims"]) == 2
    assert site_a["products"]["pure-pt"]["claims"][0]["evidence"][0]["scope"].startswith("[PLACEHOLDER:")


def test_two_builds_produce_identical_content_hash(tmp_path: Path):
    repo = _stage_repo(tmp_path / "repo", "valid_approved")
    dist1 = tmp_path / "dist1"
    dist2 = tmp_path / "dist2"

    m1 = build.build_bundles(repo, dist1)
    m2 = build.build_bundles(repo, dist2)

    hashes1 = {b["site"]: b["content_hash"] for b in m1["bundles"]}
    hashes2 = {b["site"]: b["content_hash"] for b in m2["bundles"]}
    assert hashes1 == hashes2
    assert hashes1["site-a"] != hashes1["site-b"]


@pytest.mark.parametrize("bad_status", ["draft", "withdrawn"])
def test_non_approved_claim_never_appears_both_layers(tmp_path: Path, bad_status: str):
    repo = _stage_repo(tmp_path / "repo", "valid_approved")
    claim_path = repo / "claims/pure-pt-single-polymer.yaml"
    claim_data = yaml.safe_load(claim_path.read_text(encoding="utf-8"))
    claim_data["status"] = bad_status
    claim_path.write_text(yaml.safe_dump(claim_data, sort_keys=False), encoding="utf-8")

    # Layer 1: validator blocks the build before any bundle is written
    dist_blocked = tmp_path / "dist_blocked"
    with pytest.raises(RuntimeError, match="Validation failed"):
        build.build_bundles(repo, dist_blocked)
    assert not dist_blocked.exists()

    # Layer 2: even if validator were bypassed, builder excludes non-approved claims
    dist_direct = tmp_path / "dist_direct"
    build.build_bundles(repo, dist_direct, skip_validation=True)
    site_a = json.loads((dist_direct / "site-a.json").read_text(encoding="utf-8"))
    claim_ids = [c["id"] for c in site_a["products"]["pure-pt"]["claims"]]
    assert "pure-pt-single-polymer" not in claim_ids
    assert claim_ids == ["pure-pt-recyclable-end-of-life"]
