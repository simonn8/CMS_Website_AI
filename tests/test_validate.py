from __future__ import annotations

import shutil
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import validate  # noqa: E402


def _stage_repo(tmp_path: Path, *overlays: str) -> Path:
    """Copy clean repo content into tmp_path and apply one or more fixture overlays."""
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


def test_clean_pilot_content_passes():
    res = validate.validate_repo(REPO_ROOT)
    assert res.ok, f"Expected clean pilot repo to pass, got errors: {res.errors}"
    assert res.warnings == []


def test_valid_approved_fixture_passes(tmp_path: Path):
    repo = _stage_repo(tmp_path, "valid_approved")
    res = validate.validate_repo(repo)
    assert res.ok, f"Expected approved fixture to pass, got errors: {res.errors}"
    assert res.warnings == []


def test_check_01_invalid_schema_fails(tmp_path: Path):
    repo = _stage_repo(tmp_path, "broken_01_schema")
    res = validate.validate_repo(repo)
    assert not res.ok
    assert any("schema error" in e and "'summary' is a required property" in e for e in res.errors)


def test_check_02_missing_reference_fails(tmp_path: Path):
    repo = _stage_repo(tmp_path, "valid_approved", "broken_02_missing_reference")
    res = validate.validate_repo(repo)
    assert not res.ok
    assert any("missing claim reference 'missing-claim-id'" in e for e in res.errors)


def test_check_03a_approved_claim_no_evidence_fails(tmp_path: Path):
    repo = _stage_repo(tmp_path, "valid_approved", "broken_03a_approved_claim_no_evidence")
    res = validate.validate_repo(repo)
    assert not res.ok
    assert any("approved claim must list at least one evidence ID" in e for e in res.errors)


def test_check_03b_approved_claim_withdrawn_evidence_fails(tmp_path: Path):
    repo = _stage_repo(tmp_path, "valid_approved", "broken_03b_approved_claim_withdrawn_evidence")
    res = validate.validate_repo(repo)
    assert not res.ok
    assert any("withdrawn evidence 'lab-2026-001'" in e for e in res.errors)


def test_check_04_approved_product_with_draft_claim_fails(tmp_path: Path):
    repo = _stage_repo(tmp_path, "valid_approved", "broken_04_approved_product_draft_claim")
    res = validate.validate_repo(repo)
    assert not res.ok
    assert any("non-approved claim 'pure-pt-single-polymer'" in e for e in res.errors)


def test_check_05_avoid_list_term_fails(tmp_path: Path):
    repo = _stage_repo(tmp_path, "valid_approved", "broken_05_avoid_term")
    res = validate.validate_repo(repo)
    assert not res.ok
    assert any("avoid-list term 'world-class'" in e for e in res.errors)


def test_check_06_restricted_term_without_allowed_evidence_fails(tmp_path: Path):
    repo = _stage_repo(tmp_path, "valid_approved", "broken_06_restricted_term_disallowed_evidence")
    res = validate.validate_repo(repo)
    assert not res.ok
    assert any("restricted term 'recyclable'" in e for e in res.errors)


def test_check_07_comparative_language_warns_only(tmp_path: Path):
    repo = _stage_repo(tmp_path, "valid_approved", "broken_07_comparative_warning")
    res = validate.validate_repo(repo)
    assert res.ok, f"Comparative language should warn, not fail: {res.errors}"
    assert any("comparative language" in w and "better than grass" in w for w in res.warnings)


def test_check_08_disallowed_override_fails(tmp_path: Path):
    repo = _stage_repo(tmp_path, "valid_approved", "broken_08_disallowed_override")
    res = validate.validate_repo(repo)
    assert not res.ok
    assert any("override field 'summary'" in e and "allowed_overrides" in e for e in res.errors)


def test_check_09_missing_asset_fails(tmp_path: Path):
    repo = _stage_repo(tmp_path, "broken_09_missing_asset")
    res = validate.validate_repo(repo)
    assert not res.ok
    assert any("asset file does not exist on disk: assets/nonexistent-hero.svg" in e for e in res.errors)


def test_check_10_duplicate_id_fails(tmp_path: Path):
    repo = _stage_repo(tmp_path, "broken_10_duplicate_id")
    res = validate.validate_repo(repo)
    assert not res.ok
    assert any("duplicate claim ID 'pure-pt-single-polymer'" in e for e in res.errors)


def test_cli_exits_nonzero_on_failure(tmp_path: Path):
    repo = _stage_repo(tmp_path, "broken_01_schema")
    assert validate.main(["--root", str(repo)]) == 1
    assert validate.main(["--root", str(REPO_ROOT)]) == 0
