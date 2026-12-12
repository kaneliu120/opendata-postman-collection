#!/usr/bin/env python3
"""Export the public per-source catalog that build_collection.py turns into one collection per source.

Reads a channel-edge checkout (the gateway config is not public) and keeps only what the live gateways
already publish: titles, descriptions, endpoint names and example inputs, per-row prices, free preview
availability and the public marketplace listing of each source. Private listings are left out.

Run: python3 scripts/export_catalog.py --channel-edge /path/to/channel-edge   (writes data/catalog.json)
"""
from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
AI_DEFAULT_UNIT = 5000  # EDGE_AI_DEFAULT_UNIT_PRICE_MICROUSD default


def _load(p: Path) -> dict:
    return json.loads(p.read_text(encoding="utf-8"))


def _merged(base: dict, overlay: dict | None) -> dict:
    """Same merge as the gateway: overlay keys replace the base keys."""
    out = dict(base)
    out.update(overlay or {})
    return out


def _endpoints(site: dict) -> dict:
    out = {}
    for name, ep in (site.get("endpoints") or {}).items():
        if ep is None:
            continue
        out[name] = {
            "summary": ep.get("summary") or "",
            "description": ep.get("description") or "",
            "example": ep.get("example") or {},
        }
    return out


def _unit_prices(site: dict, key: str, default: int | None, endpoints: dict) -> dict:
    block = site.get(key) or {}
    base = block.get("unitPriceMicrousd") or default
    per = block.get("endpointUnitPriceMicrousd") or {}
    return {name: int(per.get(name) or base) for name in endpoints if (per.get(name) or base)}


def export(ce: Path) -> dict:
    cfg = ce / "config"
    base = _load(cfg / "sites.json")["sites"]
    ai = _load(cfg / "ai.json")["sites"]
    x402 = _load(cfg / "x402.json")["sites"]
    apimarket = _load(cfg / "apimarket.json")["sites"]
    apihub = _load(cfg / "apihub.json")["sites"]
    agensi = _load(cfg / "agensi.json")["sites"]
    disabled = set(_load(cfg / "aggregates.json").get("disabledSources") or [])
    previews = {}
    for p in sorted((cfg / "preview-samples").glob("*.json")):
        previews[p.stem] = sorted((_load(p).get("samples") or {}).keys())

    sources = []
    for slug in sorted(ai):
        ov = ai[slug]
        if ov.get("status") != "published" or slug not in base:
            continue
        site = _merged(base[slug], ov)
        if {str(e.get("aggregate") or "") for e in (site.get("endpoints") or {}).values() if e} & disabled:
            continue
        eps = _endpoints(site)
        if not eps:
            continue
        src = {
            "slug": slug,
            "title": site.get("title") or slug,
            "shortDescription": site.get("shortDescription") or "",
            "category": site.get("category") or "Other",
            "website": site.get("website") or "",
            "endpoints": eps,
            "aiUnitPriceMicrousd": _unit_prices(site, "ai", AI_DEFAULT_UNIT, eps),
            "previewEndpoints": [n for n in previews.get(slug, []) if n in eps],
            "channels": {},
        }
        if x402.get(slug, {}).get("status") == "published":
            xs = _merged(base[slug], x402[slug])
            xeps = _endpoints(xs)
            src["channels"]["x402"] = {
                "endpoints": {n: {"example": e["example"]} for n, e in xeps.items()},
                "unitPriceMicrousd": _unit_prices(xs, "x402", None, xeps),
            }
        b = base[slug]
        hosts = [h for h in (b.get("hosts") or []) if h.endswith(".p.rapidapi.com")]
        if b.get("status") == "published" and hosts and "rapidapi.com/" in (b.get("hubUrl") or ""):
            src["channels"]["rapidapi"] = {
                "listingUrl": b["hubUrl"],
                "host": hosts[0],
                "endpoints": {n: {"example": e["example"]} for n, e in _endpoints(b).items()},
            }
        am = apimarket.get(slug) or {}
        if am.get("status") == "published" and am.get("productSlug"):
            src["channels"]["apimarket"] = {
                "listingUrl": f"https://api.market/store/opendata-best/{am['productSlug']}",
                "mcpUrl": f"https://api.market/api/mcp/opendata-best/{am['productSlug']}",
            }
        ah = apihub.get(slug) or {}
        if ah.get("status") == "published" and (ah.get("hubUrl") or "").startswith("https://"):
            src["channels"]["apihub"] = {"openapiUrl": ah["hubUrl"].rstrip("/") + "/openapi.json"}
        ag = agensi.get(slug) or {}
        if ag.get("status") == "published" and (ag.get("hubUrl") or "").startswith("https://"):
            src["channels"]["agensi"] = {"openapiUrl": ag["hubUrl"]}
        sources.append(src)

    try:
        rev = subprocess.run(["git", "-C", str(ce), "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
    except OSError:
        rev = ""
    return {"generatedFrom": f"channel-edge {rev}".strip(), "sources": sources}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--channel-edge", required=True, type=Path)
    args = ap.parse_args()
    data = export(args.channel_edge)
    (ROOT / "data").mkdir(exist_ok=True)
    (ROOT / "data" / "catalog.json").write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote data/catalog.json: {len(data['sources'])} sources")


if __name__ == "__main__":
    main()
