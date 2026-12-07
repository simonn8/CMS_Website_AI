#!/usr/bin/env python3
"""Validate Content Hub YAML files against schemas, references, rules, and assets."""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import jsonschema
import yaml

CONTENT_DIRS = {
    "product": ("products", "schemas/product.schema.json"),
    "claim": ("claims", "schemas/claim.schema.json"),
    "evidence": ("evidence", "schemas/evidence.schema.json"),
    "shared": ("shared", "schemas/shared.schema.json"),
    "site": ("sites", "schemas/site.schema.json"),
}

COMPARATIVE_PATTERNS = [
    r"than\s+natural\s+grass",
    r"better\s+than\s+grass",
    r"vs\.?\s+grass",
    r"versus\s+grass",
    r"compared\s+to\s+natural\s+grass",
    r"beats\s+natural\s+grass",
    r"outperforms\s+(?:natural\s+)?grass",
]


@dataclass
class ValidationResult:
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return len(self.errors) == 0


def _term_pattern(term: str) -> re.Pattern[str]:
    return re.compile(rf"(?<![A-Za-z0-9_]){re.escape(term)}(?![A-Za-z0-9_])", re.IGNORECASE)


def _load_yaml(path: Path) -> Any:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def _rel(path: Path, root: Path) -> str:
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return str(path)


def _iter_yaml_files(directory: Path) -> list[Path]:
    if not directory.is_dir():
        return []
    return sorted(p for p in directory.iterdir() if p.is_file() and p.suffix in {".yaml", ".yml"})


def _check_asset_exists(root: Path, rel_path_str: str) -> tuple[bool, str]:
    candidate = (root / rel_path_str).resolve()
    root_resolved = root.resolve()
    try:
        candidate.relative_to(root_resolved)
    except ValueError:
        return False, f"asset path escapes repository root: {rel_path_str}"
    if not candidate.is_file():
        return False, f"asset file does not exist on disk: {rel_path_str}"
    return True, ""


def _collect_text_fields(kind: str, data: dict[str, Any]) -> list[tuple[str, str]]:
    fields: list[tuple[str, str]] = []
    if kind == "product":
        for key in ("name", "summary", "description", "local_intro"):
            val = data.get(key)
            if isinstance(val, str):
                fields.append((key, val))
        for idx, spec in enumerate(data.get("specifications") or []):
            if isinstance(spec, dict):
                if isinstance(spec.get("label"), str):
                    fields.append((f"specifications[{idx}].label", spec["label"]))
                if isinstance(spec.get("value"), str):
                    fields.append((f"specifications[{idx}].value", spec["value"]))
    elif kind in {"claim", "shared"}:
        if isinstance(data.get("text"), str):
            fields.append(("text", data["text"]))
    return fields


def validate_repo(root: Path) -> ValidationResult:
    result = ValidationResult()
    root = root.resolve()

    # Load JSON schemas
    schemas: dict[str, dict[str, Any]] = {}
    validators: dict[str, jsonschema.Draft202012Validator] = {}
    for kind, (_, schema_rel) in CONTENT_DIRS.items():
        schema_path = root / schema_rel
        if not schema_path.is_file():
            result.errors.append(f"{schema_rel}: required schema file is missing")
            continue
        schema = json.loads(schema_path.read_text(encoding="utf-8"))
        schemas[kind] = schema
        validators[kind] = jsonschema.Draft202012Validator(schema)

    allowed_overrides = set(schemas.get("product", {}).get("allowed_overrides", []))

    # Load rule lists
    avoid_path = root / "rules/avoid-terms.yaml"
    avoid_terms: list[str] = []
    if avoid_path.is_file():
        avoid_raw = _load_yaml(avoid_path) or {}
        avoid_terms = [str(t) for t in avoid_raw.get("terms", []) if str(t).strip()]
    else:
        result.errors.append("rules/avoid-terms.yaml: missing avoid-terms rule file")

    restricted_path = root / "rules/restricted-terms.yaml"
    restricted_terms: list[str] = []
    allowed_evidence_types: set[str] = set()
    if restricted_path.is_file():
        restricted_raw = _load_yaml(restricted_path) or {}
        restricted_terms = [str(t) for t in restricted_raw.get("terms", []) if str(t).strip()]
        allowed_evidence_types = {
            str(t) for t in restricted_raw.get("allowed_evidence_types", []) if str(t).strip()
        }
    else:
        result.errors.append("rules/restricted-terms.yaml: missing restricted-terms rule file")

    avoid_regexes = [(term, _term_pattern(term)) for term in avoid_terms]
    restricted_regexes = [(term, _term_pattern(term)) for term in restricted_terms]
    comparative_regexes = [re.compile(pat, re.IGNORECASE) for pat in COMPARATIVE_PATTERNS]

    # Check 1 (Schema) & Check 10 (Unique IDs)
    records: dict[str, dict[str, tuple[Path, dict[str, Any]]]] = {k: {} for k in CONTENT_DIRS}
    all_loaded: list[tuple[str, Path, dict[str, Any]]] = []

    for kind, (dir_name, _) in CONTENT_DIRS.items():
        validator = validators.get(kind)
        for file_path in _iter_yaml_files(root / dir_name):
            rel_file = _rel(file_path, root)
            try:
                data = _load_yaml(file_path)
            except yaml.YAMLError as exc:
                result.errors.append(f"{rel_file}: invalid YAML: {exc}")
                continue
            if not isinstance(data, dict):
                result.errors.append(f"{rel_file}: expected a YAML mapping/object at top level")
                continue

            if validator is not None:
                schema_errors = sorted(validator.iter_errors(data), key=lambda e: list(e.path))
                for err in schema_errors:
                    loc = ".".join(str(p) for p in err.path)
                    prefix = f"{loc}: " if loc else ""
                    result.errors.append(f"{rel_file}: schema error: {prefix}{err.message}")

            all_loaded.append((kind, file_path, data))
            item_id = data.get("id")
            if isinstance(item_id, str) and item_id:
                if item_id in records[kind]:
                    first_file = _rel(records[kind][item_id][0], root)
                    result.errors.append(
                        f"{rel_file}: duplicate {kind} ID '{item_id}' (already defined in {first_file})"
                    )
                else:
                    records[kind][item_id] = (file_path, data)

    products = records["product"]
    claims = records["claim"]
    evidences = records["evidence"]
    shareds = records["shared"]

    # Check 2 (References), Check 3 (Evidence on approved claims), Check 4 (Approved products need approved parts),
    # Check 5 (Avoid list), Check 6 (Restricted terms need evidence), Check 7 (Comparative warnings),
    # Check 8 (Overrides), Check 9 (Assets)
    for kind, file_path, data in all_loaded:
        rel_file = _rel(file_path, root)
        status = data.get("status")

        # Check 7: Comparative language warnings (never fails)
        for field_name, text_val in _collect_text_fields(kind, data):
            for comp_re in comparative_regexes:
                match = comp_re.search(text_val)
                if match:
                    result.warnings.append(
                        f"{rel_file}: comparative language in '{field_name}' ('{match.group(0)}') — flag for human review"
                    )

        if kind == "product":
            # References: claims, shared, spec evidence
            for claim_id in data.get("claims") or []:
                if claim_id not in claims:
                    result.errors.append(f"{rel_file}: missing claim reference '{claim_id}'")
                elif status == "approved":
                    claim_status = claims[claim_id][1].get("status")
                    if claim_status != "approved":
                        result.errors.append(
                            f"{rel_file}: approved product references non-approved claim '{claim_id}' (status: '{claim_status}')"
                        )

            for shared_id in data.get("shared") or []:
                if shared_id not in shareds:
                    result.errors.append(f"{rel_file}: missing shared reference '{shared_id}'")
                elif status == "approved":
                    shared_status = shareds[shared_id][1].get("status")
                    if shared_status != "approved":
                        result.errors.append(
                            f"{rel_file}: approved product references non-approved shared text '{shared_id}' (status: '{shared_status}')"
                        )

            for idx, spec in enumerate(data.get("specifications") or []):
                if isinstance(spec, dict) and spec.get("evidence"):
                    ev_id = spec["evidence"]
                    if ev_id not in evidences:
                        result.errors.append(
                            f"{rel_file}: specifications[{idx}] references missing evidence '{ev_id}'"
                        )
                    elif status == "approved":
                        ev_status = evidences[ev_id][1].get("status")
                        if ev_status != "approved":
                            result.errors.append(
                                f"{rel_file}: approved product specification references non-approved evidence '{ev_id}' (status: '{ev_status}')"
                            )

            # Assets on disk (Check 9)
            assets = data.get("assets")
            if isinstance(assets, dict):
                for asset_key, asset_path in assets.items():
                    if isinstance(asset_path, str):
                        ok, msg = _check_asset_exists(root, asset_path)
                        if not ok:
                            result.errors.append(f"{rel_file}: asset '{asset_key}' — {msg}")

            # Avoid terms on approved product (Check 5)
            if status == "approved":
                for field_name, text_val in _collect_text_fields("product", data):
                    for term, pat in avoid_regexes:
                        if pat.search(text_val):
                            result.errors.append(
                                f"{rel_file}: avoid-list term '{term}' found in approved product field '{field_name}'"
                            )

        elif kind == "claim":
            ev_ids = data.get("evidence") or []
            linked_valid_evidence: list[dict[str, Any]] = []
            for ev_id in ev_ids:
                if ev_id not in evidences:
                    result.errors.append(f"{rel_file}: missing evidence reference '{ev_id}'")
                else:
                    ev_data = evidences[ev_id][1]
                    ev_status = ev_data.get("status")
                    if status == "approved":
                        if ev_status == "withdrawn":
                            result.errors.append(
                                f"{rel_file}: approved claim references withdrawn evidence '{ev_id}'"
                            )
                        elif ev_status != "approved":
                            result.errors.append(
                                f"{rel_file}: approved claim references non-approved evidence '{ev_id}' (status: '{ev_status}')"
                            )
                        else:
                            linked_valid_evidence.append(ev_data)

            # Check 3: approved claim must list at least one evidence ID
            if status == "approved" and len(ev_ids) == 0:
                result.errors.append(
                    f"{rel_file}: approved claim must list at least one evidence ID"
                )

            # Check 5 & Check 6 on approved claims
            if status == "approved":
                claim_text = data.get("text") if isinstance(data.get("text"), str) else ""
                for term, pat in avoid_regexes:
                    if pat.search(claim_text):
                        result.errors.append(
                            f"{rel_file}: avoid-list term '{term}' found in approved claim"
                        )
                for term, pat in restricted_regexes:
                    if pat.search(claim_text):
                        has_allowed = any(
                            ev.get("type") in allowed_evidence_types for ev in linked_valid_evidence
                        )
                        if not has_allowed:
                            allowed_str = ", ".join(sorted(allowed_evidence_types))
                            result.errors.append(
                                f"{rel_file}: restricted term '{term}' requires approved linked evidence of an allowed type ({allowed_str})"
                            )

        elif kind == "evidence":
            doc_path = data.get("document")
            if isinstance(doc_path, str):
                ok, msg = _check_asset_exists(root, doc_path)
                if not ok:
                    result.errors.append(f"{rel_file}: evidence document — {msg}")

        elif kind == "shared":
            if status == "approved":
                shared_text = data.get("text") if isinstance(data.get("text"), str) else ""
                for term, pat in avoid_regexes:
                    if pat.search(shared_text):
                        result.errors.append(
                            f"{rel_file}: avoid-list term '{term}' found in approved shared text"
                        )

        elif kind == "site":
            site_products = data.get("products") or []
            for prod_id in site_products:
                if prod_id not in products:
                    result.errors.append(f"{rel_file}: missing product reference '{prod_id}'")

            overrides = data.get("overrides")
            if isinstance(overrides, dict):
                for prod_id, prod_overrides in overrides.items():
                    if prod_id not in products:
                        result.errors.append(
                            f"{rel_file}: override references missing product '{prod_id}'"
                        )
                    if not isinstance(prod_overrides, dict):
                        continue
                    prod_approved = (
                        prod_id in products and products[prod_id][1].get("status") == "approved"
                    )
                    for field_name, override_val in prod_overrides.items():
                        # Check 8: Overrides must be allowed by product schema
                        if field_name not in allowed_overrides:
                            result.errors.append(
                                f"{rel_file}: override field '{field_name}' for product '{prod_id}' is not in allowed_overrides ({sorted(allowed_overrides)})"
                            )
                        if isinstance(override_val, str):
                            for comp_re in comparative_regexes:
                                match = comp_re.search(override_val)
                                if match:
                                    result.warnings.append(
                                        f"{rel_file}: comparative language in override '{prod_id}.{field_name}' ('{match.group(0)}') — flag for human review"
                                    )
                            if prod_approved:
                                for term, pat in avoid_regexes:
                                    if pat.search(override_val):
                                        result.errors.append(
                                            f"{rel_file}: avoid-list term '{term}' found in override '{prod_id}.{field_name}' for approved product"
                                        )

    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate Content Hub repository files.")
    parser.add_argument(
        "--root",
        type=Path,
        default=Path.cwd(),
        help="Path to Content Hub repository root (default: current directory).",
    )
    args = parser.parse_args(argv)

    res = validate_repo(args.root)
    for warning in res.warnings:
        print(f"WARNING: {warning}", file=sys.stderr)
    for error in res.errors:
        print(f"ERROR: {error}", file=sys.stderr)

    if res.ok:
        print(f"Validation passed ({len(res.warnings)} warning(s)).")
        return 0

    print(f"Validation failed with {len(res.errors)} error(s) and {len(res.warnings)} warning(s).", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
