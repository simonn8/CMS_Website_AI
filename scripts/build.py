#!/usr/bin/env python3
"""Build deterministic per-site JSON bundles and manifest.json from approved Content Hub files."""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import validate  # noqa: E402

SCHEMA_VERSION = "1"


def _load_yaml_dir(directory: Path) -> dict[str, dict[str, Any]]:
    items: dict[str, dict[str, Any]] = {}
    if not directory.is_dir():
        return items
    for path in sorted(p for p in directory.iterdir() if p.is_file() and p.suffix in {".yaml", ".yml"}):
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        if isinstance(data, dict) and isinstance(data.get("id"), str):
            items[data["id"]] = data
    return items


def _get_bundle_version(root: Path) -> str:
    try:
        proc = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=root,
            capture_output=True,
            text=True,
            check=True,
        )
        sha = proc.stdout.strip()
        return sha or "local"
    except (subprocess.SubprocessError, OSError):
        return "local"


def _canonical_hash(payload: dict[str, Any]) -> str:
    body = {
        k: v
        for k, v in payload.items()
        if k not in {"built_at", "bundle_version", "content_hash"}
    }
    canonical = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _evidence_summary(ev: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": ev["id"],
        "type": ev["type"],
        "title": ev["title"],
        "date": ev["date"],
        "document": ev["document"],
        "scope": ev["scope"],
    }


def build_bundles(
    root: Path,
    dist_dir: Path | None = None,
    *,
    skip_validation: bool = False,
) -> dict[str, Any]:
    root = root.resolve()
    out_dir = (dist_dir if dist_dir is not None else root / "dist").resolve()

    if not skip_validation:
        res = validate.validate_repo(root)
        for warning in res.warnings:
            print(f"WARNING: {warning}", file=sys.stderr)
        if not res.ok:
            for error in res.errors:
                print(f"ERROR: {error}", file=sys.stderr)
            raise RuntimeError(f"Validation failed with {len(res.errors)} error(s); build aborted.")

    product_schema = json.loads((root / "schemas/product.schema.json").read_text(encoding="utf-8"))
    allowed_overrides = set(product_schema.get("allowed_overrides", []))
    profile_schema_path = root / "schemas/profile.schema.json"
    allowed_profile_overrides = (
        set(json.loads(profile_schema_path.read_text(encoding="utf-8")).get("allowed_overrides", []))
        if profile_schema_path.is_file()
        else set()
    )

    products = _load_yaml_dir(root / "products")
    profiles = _load_yaml_dir(root / "profiles")
    claims = _load_yaml_dir(root / "claims")
    evidences = _load_yaml_dir(root / "evidence")
    shareds = _load_yaml_dir(root / "shared")
    sites = _load_yaml_dir(root / "sites")

    bundle_version = _get_bundle_version(root)
    built_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    out_dir.mkdir(parents=True, exist_ok=True)
    manifest_bundles: list[dict[str, Any]] = []

    for site_id in sorted(sites):
        site = sites[site_id]
        site_overrides = site.get("overrides") or {}
        resolved_products: dict[str, Any] = {}

        for product_id in site.get("products") or []:
            product = products.get(product_id)
            if not product or product.get("status") != "approved":
                continue

            resolved_specs: list[dict[str, Any]] = []
            for spec in product.get("specifications") or []:
                spec_entry: dict[str, Any] = {
                    "label": spec["label"],
                    "value": spec["value"],
                }
                ev_id = spec.get("evidence")
                if ev_id:
                    ev = evidences.get(ev_id)
                    if ev and ev.get("status") == "approved":
                        spec_entry["evidence"] = _evidence_summary(ev)
                resolved_specs.append(spec_entry)

            resolved_claims: list[dict[str, Any]] = []
            for claim_id in product.get("claims") or []:
                claim = claims.get(claim_id)
                if not claim or claim.get("status") != "approved":
                    continue
                resolved_ev = [
                    _evidence_summary(evidences[ev_id])
                    for ev_id in (claim.get("evidence") or [])
                    if ev_id in evidences and evidences[ev_id].get("status") == "approved"
                ]
                resolved_claims.append(
                    {
                        "id": claim["id"],
                        "text": claim["text"],
                        "reviewed_by": claim.get("reviewed_by"),
                        "reviewed_on": claim.get("reviewed_on"),
                        "evidence": resolved_ev,
                    }
                )

            resolved_shared: list[dict[str, Any]] = []
            for shared_id in product.get("shared") or []:
                shared_item = shareds.get(shared_id)
                if not shared_item or shared_item.get("status") != "approved":
                    continue
                resolved_shared.append(
                    {
                        "id": shared_item["id"],
                        "text": shared_item["text"],
                    }
                )

            raw_product_overrides = site_overrides.get(product_id) or {}
            resolved_overrides: dict[str, dict[str, Any]] = {}
            for field_name in sorted(raw_product_overrides):
                if field_name in allowed_overrides:
                    resolved_overrides[field_name] = {
                        "value": raw_product_overrides[field_name],
                        "overridden": True,
                    }

            product_entry: dict[str, Any] = {
                "id": product["id"],
                "name": product["name"],
                "version": product["version"],
                "summary": product["summary"],
                "description": product["description"],
                "specifications": resolved_specs,
                "claims": resolved_claims,
                "assets": dict(sorted((product.get("assets") or {}).items())),
                "shared": resolved_shared,
                "overrides": resolved_overrides,
            }
            if "local_intro" in product and isinstance(product["local_intro"], str):
                product_entry["local_intro"] = product["local_intro"]

            resolved_products[product_id] = product_entry

        resolved_profiles: dict[str, Any] = {}
        for profile_id in site.get("profiles") or []:
            profile = profiles.get(profile_id)
            if not profile or profile.get("status") != "approved":
                continue
            raw_prof_overrides = site_overrides.get(profile_id) or {}
            resolved_prof_overrides: dict[str, dict[str, Any]] = {}
            for field_name in sorted(raw_prof_overrides):
                if field_name in allowed_profile_overrides:
                    resolved_prof_overrides[field_name] = {
                        "value": raw_prof_overrides[field_name],
                        "overridden": True,
                    }
            resolved_profiles[profile_id] = {
                "id": profile["id"],
                "name": profile["name"],
                "version": profile["version"],
                "location": profile["location"],
                "taglines": list(profile.get("taglines") or []),
                "hero_lead": profile["hero_lead"],
                "status_primary": profile["status_primary"],
                "status_secondary": profile["status_secondary"],
                "about_paragraphs": list(profile.get("about_paragraphs") or []),
                "education": list(profile.get("education") or []),
                "experience": list(profile.get("experience") or []),
                "competencies": list(profile.get("competencies") or []),
                "contact_note": profile["contact_note"],
                "overrides": resolved_prof_overrides,
            }

        bundle: dict[str, Any] = {
            "schema_version": SCHEMA_VERSION,
            "site": site_id,
            "market": site["market"],
            "locale": site["locale"],
            "bundle_version": bundle_version,
            "built_at": built_at,
            "products": resolved_products,
        }
        if site.get("profiles"):
            bundle["profiles"] = resolved_profiles
        bundle["content_hash"] = _canonical_hash(bundle)

        bundle_file = out_dir / f"{site_id}.json"
        bundle_file.write_text(
            json.dumps(bundle, indent=2, sort_keys=False, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        manifest_entry: dict[str, Any] = {
            "site": site_id,
            "file": f"{site_id}.json",
            "content_hash": bundle["content_hash"],
            "bundle_version": bundle_version,
            "built_at": built_at,
            "product_count": len(resolved_products),
        }
        if site.get("profiles"):
            manifest_entry["profile_count"] = len(resolved_profiles)
        manifest_bundles.append(manifest_entry)

    manifest = {
        "schema_version": SCHEMA_VERSION,
        "bundle_version": bundle_version,
        "built_at": built_at,
        "bundles": manifest_bundles,
    }
    (out_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=False, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build per-site Content Hub JSON bundles.")
    parser.add_argument("--root", type=Path, default=Path.cwd(), help="Repository root directory.")
    parser.add_argument("--dist", type=Path, default=None, help="Output dist directory (default: <root>/dist).")
    args = parser.parse_args(argv)

    try:
        manifest = build_bundles(args.root, args.dist)
    except RuntimeError as exc:
        print(f"Build failed: {exc}", file=sys.stderr)
        return 1

    print(f"Built {len(manifest['bundles'])} site bundle(s) into {(args.dist or args.root / 'dist')}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
