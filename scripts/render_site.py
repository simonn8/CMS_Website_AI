#!/usr/bin/env python3
"""Render static HTML demo sites from built JSON bundles using the Python standard library only."""

from __future__ import annotations

import argparse
import html
import json
import shutil
import string
from pathlib import Path
from typing import Any


def _esc(value: Any) -> str:
    return html.escape(str(value), quote=True)


def _load_template(templates_dir: Path, name: str) -> string.Template:
    return string.Template((templates_dir / name).read_text(encoding="utf-8"))


def _resolve_field(product: dict[str, Any], field_name: str) -> str | None:
    overrides = product.get("overrides") or {}
    if field_name in overrides and isinstance(overrides[field_name], dict):
        val = overrides[field_name].get("value")
        if isinstance(val, str):
            return val
    hub_val = product.get(field_name)
    if isinstance(hub_val, str):
        return hub_val
    return None


def _render_specifications(specs: list[dict[str, Any]]) -> str:
    if not specs:
        return "<p class=\"muted\">None listed.</p>"
    rows: list[str] = []
    for spec in specs:
        label = _esc(spec.get("label", ""))
        value = _esc(spec.get("value", ""))
        ev = spec.get("evidence")
        ev_cell = _esc(ev["id"]) if isinstance(ev, dict) and ev.get("id") else "—"
        rows.append(f"<tr><td>{label}</td><td>{value}</td><td><code>{ev_cell}</code></td></tr>")
    return (
        "<table><thead><tr><th>Specification</th><th>Value</th><th>Evidence</th></tr></thead>"
        f"<tbody>{''.join(rows)}</tbody></table>"
    )


def _render_claims(claims: list[dict[str, Any]]) -> str:
    if not claims:
        return "<p class=\"muted\">None listed.</p>"
    items: list[str] = []
    for claim in claims:
        claim_text = _esc(claim.get("text", ""))
        ev_list = claim.get("evidence") or []
        if ev_list:
            ev_items = []
            for ev in ev_list:
                ev_id = _esc(ev.get("id", ""))
                ev_type = _esc(ev.get("type", ""))
                ev_title = _esc(ev.get("title", ""))
                ev_scope = _esc(ev.get("scope", ""))
                ev_items.append(
                    f"<li><strong>{ev_title}</strong> (<code>{ev_id}</code>, {ev_type})<br>"
                    f"<span>Scope: {ev_scope}</span></li>"
                )
            ev_html = (
                "<details><summary>Evidence scope</summary>"
                f"<ul>{''.join(ev_items)}</ul></details>"
            )
        else:
            ev_html = ""
        items.append(f'<li class="claim-card"><p>{claim_text}</p>{ev_html}</li>')
    return f'<ul class="claims-grid">{"".join(items)}</ul>'


def _render_shared(shared_items: list[dict[str, Any]]) -> str:
    if not shared_items:
        return "<p class=\"muted\">None listed.</p>"
    parts = [
        f'<article class="shared-item"><p>{_esc(item.get("text", ""))}</p></article>'
        for item in shared_items
    ]
    return "".join(parts)


def _render_hero_media(assets: dict[str, Any], product_name_esc: str) -> str:
    hero_path = assets.get("hero_image")
    if isinstance(hero_path, str) and hero_path.strip():
        src = _esc(f"../{hero_path.lstrip('/')}")
        return (
            f'<div class="hero-media">'
            f'<img src="{src}" alt="{product_name_esc}">'
            f"</div>"
        )
    return '<div class="hero-media"><p class="muted">No product image configured.</p></div>'


def _render_asset_actions(assets: dict[str, Any]) -> str:
    datasheet_path = assets.get("datasheet")
    if isinstance(datasheet_path, str) and datasheet_path.strip():
        href = _esc(f"../{datasheet_path.lstrip('/')}")
        return f'<a class="btn" href="{href}">Download Datasheet</a>'
    return ""


def _render_overrides_list(products: dict[str, Any], profiles: dict[str, Any] | None = None) -> str:
    items: list[str] = []
    for collection in (products, profiles or {}):
        for item_id in sorted(collection):
            item = collection[item_id]
            overrides = item.get("overrides") or {}
            for field_name in sorted(overrides):
                entry = overrides[field_name]
                if isinstance(entry, dict) and entry.get("overridden"):
                    items.append(
                        f"<li><code>{_esc(item_id)}.{_esc(field_name)}</code> "
                        f"(overridden): {_esc(entry.get('value', ''))}</li>"
                    )
    if not items:
        return "<p class=\"muted\">No overridden fields.</p>"
    return f"<ul>{''.join(items)}</ul>"


def _render_profile_about(paragraphs: list[str]) -> str:
    if not paragraphs:
        return '<p class="muted">None listed.</p>'
    return "".join(f"<p>{_esc(p)}</p>" for p in paragraphs)


def _render_profile_experience(entries: list[dict[str, Any]]) -> str:
    if not entries:
        return '<p class="muted">None listed.</p>'
    cards: list[str] = []
    for exp in entries:
        bullets = "".join(f"<li>{_esc(b)}</li>" for b in (exp.get("bullets") or []))
        skills = " &middot; ".join(f"<code>{_esc(s)}</code>" for s in (exp.get("skills") or []))
        cards.append(
            f'<article class="claim-card" style="margin-bottom: 0.9rem;">'
            f'<p class="eyebrow">{_esc(exp.get("period", ""))} ({_esc(exp.get("tag", ""))})</p>'
            f'<h3>{_esc(exp.get("title", ""))} — {_esc(exp.get("company", ""))}</h3>'
            f"<ul>{bullets}</ul>"
            f'<p class="muted">{skills}</p>'
            f"</article>"
        )
    return "".join(cards)


def _render_profile_education(entries: list[dict[str, Any]]) -> str:
    if not entries:
        return '<p class="muted">None listed.</p>'
    rows = "".join(
        f"<tr><td><code>{_esc(e.get('period', ''))}</code></td>"
        f"<td><strong>{_esc(e.get('title', ''))}</strong></td>"
        f"<td>{_esc(e.get('subtitle', ''))}</td></tr>"
        for e in entries
    )
    return (
        '<div class="table-wrap"><table><thead><tr><th>Period</th><th>Title</th><th>Details</th></tr></thead>'
        f"<tbody>{rows}</tbody></table></div>"
    )


def _render_profile_competencies(entries: list[dict[str, Any]]) -> str:
    if not entries:
        return '<p class="muted">None listed.</p>'
    return "".join(
        f'<article class="shared-item"><p class="eyebrow">{_esc(c.get("label", ""))}</p>'
        f'<p>{_esc(c.get("summary", ""))}</p></article>'
        for c in entries
    )


def render_sites(
    dist_dir: Path,
    templates_dir: Path,
    site_out_dir: Path | None = None,
    assets_dir: Path | None = None,
) -> Path:
    dist_dir = dist_dir.resolve()
    templates_dir = templates_dir.resolve()
    out_root = (site_out_dir if site_out_dir is not None else dist_dir / "site").resolve()

    manifest_path = dist_dir / "manifest.json"
    if not manifest_path.is_file():
        raise FileNotFoundError(f"Missing manifest.json in {dist_dir}; run scripts/build.py first.")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    root_tpl = _load_template(templates_dir, "root_index.html")
    site_tpl = _load_template(templates_dir, "site_index.html")
    product_tpl = _load_template(templates_dir, "product.html")
    status_tpl = _load_template(templates_dir, "status.html")
    profile_tpl = (
        _load_template(templates_dir, "profile.html")
        if (templates_dir / "profile.html").is_file()
        else None
    )

    if out_root.exists():
        shutil.rmtree(out_root)
    out_root.mkdir(parents=True, exist_ok=True)

    styles_src = templates_dir / "styles.css"
    if styles_src.is_file():
        shutil.copy2(styles_src, out_root / "styles.css")

    resolved_assets = assets_dir.resolve() if assets_dir is not None else (templates_dir.parent / "assets")
    if resolved_assets.is_dir():
        shutil.copytree(resolved_assets, out_root / "assets")

    # Copy manifest.json and site bundle JSON files into dist/site/ so Pages serves both HTML and JSON bundles
    shutil.copy2(manifest_path, out_root / "manifest.json")

    root_rows: list[str] = []
    for entry in manifest.get("bundles", []):
        site_id = entry["site"]
        bundle_file = entry["file"]
        bundle_src = dist_dir / bundle_file
        shutil.copy2(bundle_src, out_root / bundle_file)

        bundle = json.loads(bundle_src.read_text(encoding="utf-8"))
        site_dir = out_root / site_id
        site_dir.mkdir(parents=True, exist_ok=True)

        products: dict[str, Any] = bundle.get("products") or {}
        profiles: dict[str, Any] = bundle.get("profiles") or {}
        locale_esc = _esc(bundle.get("locale", "en"))
        market_esc = _esc(bundle.get("market", ""))
        site_id_esc = _esc(site_id)
        theme_class = _esc(f"theme-{site_id}")

        cards: list[str] = []
        for product_id in sorted(products):
            product = products[product_id]
            p_name = _esc(product.get("name", product_id))
            p_summary = _esc(product.get("summary", ""))
            p_file = _esc(f"{product_id}.html")
            cards.append(
                f'<article class="card">'
                f'<div><h3><a href="{p_file}">{p_name}</a></h3><p class="muted">{p_summary}</p></div>'
                f'<div><a class="btn" href="{p_file}">View Product</a></div>'
                f"</article>"
            )

            local_intro = _resolve_field(product, "local_intro")
            local_intro_section = (
                f'<section class="local-intro"><h2>Local Introduction</h2>'
                f"<p>{_esc(local_intro)}</p></section>"
                if local_intro
                else ""
            )

            assets = product.get("assets") or {}
            product_html = product_tpl.substitute(
                locale=locale_esc,
                theme_class=theme_class,
                site_id=site_id_esc,
                market=market_esc,
                product_name=p_name,
                product_version=_esc(product.get("version", "")),
                local_intro_section=local_intro_section,
                summary=p_summary,
                description=_esc(product.get("description", "")),
                hero_media_section=_render_hero_media(assets, p_name),
                asset_actions=_render_asset_actions(assets),
                specifications_section=_render_specifications(product.get("specifications") or []),
                claims_section=_render_claims(product.get("claims") or []),
                shared_section=_render_shared(product.get("shared") or []),
            )
            (site_dir / f"{product_id}.html").write_text(product_html, encoding="utf-8")

        for profile_id in sorted(profiles):
            profile = profiles[profile_id]
            prof_name = _esc(profile.get("name", profile_id))
            hero_lead = _resolve_field(profile, "hero_lead") or ""
            contact_note = _resolve_field(profile, "contact_note") or ""
            prof_file = _esc(f"{profile_id}.html")
            cards.append(
                f'<article class="card">'
                f'<div><h3><a href="{prof_file}">{prof_name}</a></h3><p class="muted">{_esc(hero_lead)}</p></div>'
                f'<div><a class="btn" href="{prof_file}">View Profile</a></div>'
                f"</article>"
            )
            if profile_tpl is not None:
                taglines_str = " / ".join(str(t) for t in (profile.get("taglines") or []))
                profile_html = profile_tpl.substitute(
                    locale=locale_esc,
                    theme_class=theme_class,
                    site_id=site_id_esc,
                    market=market_esc,
                    location=_esc(profile.get("location", "")),
                    taglines=_esc(taglines_str),
                    profile_name=prof_name,
                    profile_version=_esc(profile.get("version", "")),
                    hero_lead=_esc(hero_lead),
                    status_primary=_esc(profile.get("status_primary", "")),
                    status_secondary=_esc(profile.get("status_secondary", "")),
                    about_section=_render_profile_about(profile.get("about_paragraphs") or []),
                    experience_section=_render_profile_experience(profile.get("experience") or []),
                    education_section=_render_profile_education(profile.get("education") or []),
                    competencies_section=_render_profile_competencies(profile.get("competencies") or []),
                    contact_note=_esc(contact_note),
                )
                (site_dir / f"{profile_id}.html").write_text(profile_html, encoding="utf-8")

        products_section = "".join(cards) if cards else '<p class="muted">No approved content.</p>'

        site_index_html = site_tpl.substitute(
            locale=locale_esc,
            theme_class=theme_class,
            site_id=site_id_esc,
            market=market_esc,
            products_section=products_section,
        )
        (site_dir / "index.html").write_text(site_index_html, encoding="utf-8")

        total_items = len(products) + len(profiles)
        status_html = status_tpl.substitute(
            locale=locale_esc,
            theme_class=theme_class,
            site_id=site_id_esc,
            market=market_esc,
            schema_version=_esc(bundle.get("schema_version", "")),
            bundle_version=_esc(bundle.get("bundle_version", "")),
            built_at=_esc(bundle.get("built_at", "")),
            content_hash=_esc(bundle.get("content_hash", "")),
            product_count=_esc(total_items),
            bundle_file=_esc(bundle_file),
            overrides_section=_render_overrides_list(products, profiles),
        )
        (site_dir / "status.html").write_text(status_html, encoding="utf-8")

        root_rows.append(
            f"<tr>"
            f"<td><a href=\"{site_id_esc}/index.html\">{site_id_esc}</a></td>"
            f"<td>{_esc(total_items)}</td>"
            f"<td><code>{_esc(entry.get('content_hash', ''))}</code></td>"
            f"<td><a href=\"{site_id_esc}/index.html\">Site</a> | "
            f"<a href=\"{site_id_esc}/status.html\">Status</a> | "
            f"<a href=\"{_esc(bundle_file)}\">JSON</a></td>"
            f"</tr>"
        )

    root_html = root_tpl.substitute(
        bundle_version=_esc(manifest.get("bundle_version", "")),
        built_at=_esc(manifest.get("built_at", "")),
        site_rows="".join(root_rows),
    )
    (out_root / "index.html").write_text(root_html, encoding="utf-8")
    return out_root


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Render static HTML demo sites from dist bundles.")
    parser.add_argument("--root", type=Path, default=Path.cwd(), help="Repository root directory.")
    parser.add_argument("--dist", type=Path, default=None, help="Dist directory (default: <root>/dist).")
    parser.add_argument("--templates", type=Path, default=None, help="Templates directory (default: <root>/templates).")
    parser.add_argument("--assets", type=Path, default=None, help="Assets directory (default: <root>/assets).")
    args = parser.parse_args(argv)

    root = args.root.resolve()
    dist_dir = args.dist if args.dist is not None else root / "dist"
    templates_dir = args.templates if args.templates is not None else root / "templates"
    assets_dir = args.assets if args.assets is not None else root / "assets"

    out_root = render_sites(dist_dir, templates_dir, assets_dir=assets_dir)
    print(f"Rendered static demo sites into {out_root}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
