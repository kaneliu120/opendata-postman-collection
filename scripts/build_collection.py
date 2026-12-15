#!/usr/bin/env python3
"""Build the OpenData Postman Collection (v2.1) and environment template.

Run: python3 scripts/build_collection.py  (writes the two JSON files at the repo root)
"""
from __future__ import annotations

import json
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NS = uuid.UUID("6f1d2c3e-0d6a-4f0e-9a51-0a0e0da70000")
SCHEMA = "https://schema.getpostman.com/json/collection/v2.1.0/collection.json"

VERTICALS = [
    ("Local businesses", "google-maps-scraper", "search", {"searchQuery": "coffee in Chicago", "maxResults": 3}),
    ("Jobs", "indeed-com", "search", {"keyword": "pharmacist", "location": "Phoenix, AZ", "country": "us", "maxResults": 3}),
    ("eCommerce", "amazon-com", "search", {"keywords": ["usb hub"], "market": "US", "scrapeDetails": False, "enrichDetails": False, "maxResults": 3}),
    ("Real estate", "zillow-com", "search", {"location": "Austin, TX", "listingType": "sale", "enrichDetails": False, "expandUnits": False, "maxResults": 3}),
    ("Travel", "booking-com", "search", {"destination": "Singapore", "currency": "USD", "enrichDetails": False, "maxResults": 3}),
    ("Events & tickets", "ticketmaster-com", "search", {"mode": "search", "query": "concert", "market": "us", "maxResults": 3}),
    ("Reviews", "yelp-com", "search", {"searchType": "auto", "findDesc": "pizza", "findLoc": "New York, NY", "market": "us", "sortBy": "recommended", "maxResults": 3}),
    ("Social & community", "reddit-com", "search", {"subreddits": ["forhire"], "sort": "new", "timeFilter": "week", "includeComments": False, "maxResults": 3}),
    ("Mobile apps", "play-google-com", "search", {"q": "flashlight", "maxResults": 3}),
    ("B2B suppliers", "thomasnet-com", "search", {"query": "precision castings", "maxResults": 3}),
    ("Food delivery", "wolt-com", "search", {"country": "FIN", "city": "helsinki", "maxResults": 3}),
]

# Tags requests from this collection as the Postman channel in OpenData's own source report.
# Safe to delete; requests work the same without it.
SRC_HEADER = {"key": "x-opendata-src", "value": "postman", "description": "Tells OpenData this request came from the Postman collection. Optional."}

MCP_HEADERS = [
    {"key": "Content-Type", "value": "application/json"},
    {"key": "Accept", "value": "application/json, text/event-stream"},
    {"key": "MCP-Protocol-Version", "value": "2025-06-18"},
    SRC_HEADER,
]

# Shop links carry utm tags so sign-ups from the collection show up as Postman traffic.
SHOP_UTM = "?utm_source=postman&utm_medium=collection"
SHOP_KEY_URL = "https://shop.opendata.best/pages/account/ai" + SHOP_UTM
SHOP_BALANCE_URL = "https://shop.opendata.best/pages/account/balance" + SHOP_UTM


def _id(name: str) -> str:
    return str(uuid.uuid5(NS, name))


def _test(lines: list[str]) -> list[dict]:
    return [{"listen": "test", "script": {"type": "text/javascript", "exec": lines}}]


def _url(base_var: str, path: str) -> dict:
    return {"raw": "{{" + base_var + "}}" + path, "host": ["{{" + base_var + "}}"], "path": [p for p in path.split("/") if p]}


def rpc_item(name: str, base_var: str, path: str, method: str, params: dict, *, desc: str, tests: list[str], auth: bool) -> dict:
    body = {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}
    request = {
        "method": "POST",
        "header": MCP_HEADERS,
        "body": {"mode": "raw", "raw": json.dumps(body, indent=2), "options": {"raw": {"language": "json"}}},
        "url": _url(base_var, path),
        "description": desc,
    }
    if not auth:
        request["auth"] = {"type": "noauth"}
    return {"id": _id(base_var + path + name), "name": name, "request": request, "event": _test(tests)}


def rest_item(name: str, slug: str, ep: str, body: dict, *, desc: str) -> dict:
    return {
        "id": _id("x402 " + name),
        "name": name,
        "request": {
            "method": "POST",
            "header": [{"key": "Content-Type", "value": "application/json"}, SRC_HEADER],
            "body": {"mode": "raw", "raw": json.dumps(body, indent=2), "options": {"raw": {"language": "json"}}},
            "url": _url("x402BaseUrl", f"/s/{slug}/v1/{ep}"),
            "description": desc,
        },
        "event": _test([
            "pm.test('Unpaid call returns the x402 quote (402, nothing charged)', function () {",
            "  pm.expect(pm.response.code).to.eql(402);",
            "  pm.expect(pm.response.headers.has('PAYMENT-REQUIRED')).to.be.true;",
            "  const q = pm.response.json();",
            "  pm.expect(q.x402Version).to.eql(2);",
            "  pm.expect(q.accepts.length).to.be.above(0);",
            "  pm.expect(q.charged).to.eql(false);",
            "});",
        ]),
    }


def get_item(name: str, base_var: str, path: str, desc: str, check: str) -> dict:
    return {
        "id": _id("get " + name),
        "name": name,
        "request": {"method": "GET", "header": [SRC_HEADER], "url": _url(base_var, path), "description": desc, "auth": {"type": "noauth"}},
        "event": _test(["pm.test('200 OK', function () { pm.response.to.have.status(200); });", check]),
    }


JSON_OK = [
    "pm.test('200 OK with a JSON-RPC result', function () {",
    "  pm.response.to.have.status(200);",
    "  pm.expect(pm.response.json().result).to.exist;",
    "});",
]
NEEDS_KEY = [
    "pm.test('Authorized (set opendataApiKey in the environment)', function () {",
    "  if (pm.response.code === 401) { console.warn('401: set opendataApiKey to an odk_... key from " + SHOP_KEY_URL + "'); }",
    "  pm.response.to.have.status(200);",
    "  pm.expect(pm.response.json().result).to.exist;",
    "});",
]
STORE_JOB = [
    "try {",
    "  const jobId = JSON.parse(pm.response.json().result.content[0].text).jobId;",
    "  if (jobId) { pm.environment.set('jobId', jobId); }",
    "} catch (e) {}",
]
INIT = {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "postman", "version": "1.0"}}


def build() -> tuple[dict, dict]:
    key_folder = {
        "id": _id("folder api-key mcp"),
        "name": "1. MCP with API key (ai.opendata.best/mcp)",
        "description": (
            "Account-billed access. Every request sends `Authorization: Bearer {{opendataApiKey}}` (an OpenData API key, `odk_...`, "
            f"from {SHOP_KEY_URL}; new accounts can claim a US$1 free credit once at "
            f"{SHOP_BALANCE_URL}). The endpoint is stateless HTTP JSON-RPC 2.0 "
            "(MCP Streamable HTTP), so each request works on its own. Rows are billed per delivered row from the key's prepaid "
            "account; zero-row and failed calls are never charged. Start with small `maxResults` values."
        ),
        "auth": {"type": "bearer", "bearer": [{"key": "token", "value": "{{opendataApiKey}}", "type": "string"}]},
        "item": [
            rpc_item("initialize", "aiBaseUrl", "/mcp", "initialize", INIT, desc="MCP handshake: server info and capabilities.", tests=NEEDS_KEY, auth=True),
            rpc_item("tools/list", "aiBaseUrl", "/mcp", "tools/list", {}, desc="Lists the available tools.", tests=NEEDS_KEY, auth=True),
            rpc_item("tools/call search_sources", "aiBaseUrl", "/mcp", "tools/call",
                     {"name": "search_sources", "arguments": {"query": "jobs", "limit": 10}},
                     desc="Free. Find sources by site or category word.", tests=NEEDS_KEY, auth=True),
            rpc_item("tools/call describe_source", "aiBaseUrl", "/mcp", "tools/call",
                     {"name": "describe_source", "arguments": {"site": "google-maps-scraper"}},
                     desc="Free. Endpoints, input schema, example call, per-row price and max rows for one site.", tests=NEEDS_KEY, auth=True),
            {
                "id": _id("folder run_extraction"),
                "name": "tools/call run_extraction (11 example verticals)",
                "description": "Paid per delivered row. Each request runs one small job (maxResults 3) and stores its jobId for get_job_results.",
                "item": [
                    rpc_item(f"{vert}: {slug} {ep}", "aiBaseUrl", "/mcp", "tools/call",
                             {"name": "run_extraction", "arguments": {"site": slug, "endpoint": ep, "arguments": args}},
                             desc=f"{vert}. Runs `{slug}` `{ep}` and returns rows synchronously.", tests=NEEDS_KEY + STORE_JOB, auth=True)
                    for vert, slug, ep, args in VERTICALS
                ],
            },
            rpc_item("tools/call get_job_results", "aiBaseUrl", "/mcp", "tools/call",
                     {"name": "get_job_results", "arguments": {"jobId": "{{jobId}}", "offset": 0}},
                     desc="Reads further rows of a job. Only rows never delivered before are billed.", tests=NEEDS_KEY, auth=True),
            rpc_item("tools/call get_account_usage", "aiBaseUrl", "/mcp", "tools/call",
                     {"name": "get_account_usage", "arguments": {}},
                     desc="OpenData balance, held amount and rows delivered in the last 24 hours.", tests=NEEDS_KEY, auth=True),
        ],
    }
    public_folder = {
        "id": _id("folder public mcp"),
        "name": "2. AI free trial, no account (ai.opendata.best/public/mcp)",
        "description": "Browse the catalog without an account. Running jobs needs an API key (folder 1) or x402 (folder 3).",
        "auth": {"type": "noauth"},
        "item": [
            rpc_item("initialize (public)", "aiBaseUrl", "/public/mcp", "initialize", INIT, desc="MCP handshake on the AI free trial endpoint.", tests=JSON_OK, auth=False),
            rpc_item("tools/list (public)", "aiBaseUrl", "/public/mcp", "tools/list", {}, desc="Tool list.", tests=JSON_OK, auth=False),
            rpc_item("search_sources (public)", "aiBaseUrl", "/public/mcp", "tools/call",
                     {"name": "search_sources", "arguments": {"query": "hotels", "limit": 5}}, desc="Search the source catalog.", tests=JSON_OK, auth=False),
            rpc_item("describe_source (public)", "aiBaseUrl", "/public/mcp", "tools/call",
                     {"name": "describe_source", "arguments": {"site": "amazon-com"}}, desc="Inputs, example and price for one site.", tests=JSON_OK, auth=False),
        ],
    }
    x402_folder = {
        "id": _id("folder x402 rest"),
        "name": "3. Keyless REST over x402 (x402.opendata.best)",
        "description": (
            "No account and no API key: each call is paid in USDC over the x402 protocol (Base, Polygon, Arbitrum, Monad, World Chain, "
            "Solana). Sent without payment, a request returns HTTP 402 with the price quote in the `PAYMENT-REQUIRED` header and the JSON "
            "body, and nothing is charged. Postman cannot sign payments; to complete a paid call use an x402 client (for example the "
            "`x402` Python SDK or `@x402/fetch`) that signs the quote and resends it as `PAYMENT-SIGNATURE`. API keys are not accepted "
            "on these REST routes."
        ),
        "auth": {"type": "noauth"},
        "item": [rest_item(f"{vert}: POST /s/{slug}/v1/{ep}", slug, ep, args, desc=f"{vert}. Returns the x402 quote when unpaid.")
                 for vert, slug, ep, args in VERTICALS]
        + [get_item("Health: google-maps-scraper", "x402BaseUrl", "/s/google-maps-scraper/v1/health", "Free readiness check (never 402).",
                    "pm.test('reports status', function () { pm.expect(pm.response.json()).to.be.an('object'); });")],
    }
    discovery_folder = {
        "id": _id("folder discovery"),
        "name": "4. Discovery documents",
        "description": "Machine-readable discovery files for agents and directories.",
        "auth": {"type": "noauth"},
        "item": [
            get_item("OpenAPI (ai)", "aiBaseUrl", "/openapi.json", "OpenAPI 3.1 with BearerAuth for /mcp.",
                     "pm.test('declares BearerAuth', function () { pm.expect(pm.response.json().components.securitySchemes.BearerAuth).to.exist; });"),
            get_item("OpenAPI (x402)", "x402BaseUrl", "/openapi.json", "OpenAPI 3.1 for the keyless x402 REST routes.",
                     "pm.test('lists paths', function () { pm.expect(Object.keys(pm.response.json().paths).length).to.be.above(10); });"),
            get_item("A2A agent card", "aiBaseUrl", "/.well-known/agent-card.json", "A2A v1.0 agent card.",
                     "pm.test('has a name', function () { pm.expect(pm.response.json().name).to.be.a('string'); });"),
            get_item("MCP server card", "aiBaseUrl", "/.well-known/mcp/server-card.json", "MCP server card.",
                     "pm.test('is JSON', function () { pm.expect(pm.response.json()).to.be.an('object'); });"),
            get_item("x402 resource list", "x402BaseUrl", "/.well-known/x402", "All paid x402 resources.",
                     "pm.test('lists resources', function () { pm.expect(pm.response.json().resources.length).to.be.above(10); });"),
            get_item("llms.txt", "aiBaseUrl", "/llms.txt", "LLM-friendly summary.",
                     "pm.test('mentions OpenData', function () { pm.expect(pm.response.text()).to.include('OpenData'); });"),
        ],
    }
    collection = {
        "info": {
            "_postman_id": _id("collection"),
            "name": "OpenData Shop - Web Data API (MCP + x402)",
            "description": (
                "Real-time structured public web data for AI agents and apps: local businesses, jobs, products, property, travel, "
                "events, reviews, social, apps, B2B suppliers and food delivery.\n\n"
                "- **With an API key**: `POST {{aiBaseUrl}}/mcp` (JSON-RPC 2.0, `Authorization: Bearer odk_...`). Get a key at "
                f"{SHOP_KEY_URL}; new accounts can claim a US$1 free credit once at "
                f"{SHOP_BALANCE_URL}.\n"
                "- **AI free trial**: `POST {{aiBaseUrl}}/public/mcp`, no account.\n"
                "- **Without an account**: `POST {{x402BaseUrl}}/s/<site>/v1/<endpoint>`, paid per call over x402.\n\n"
                "Priced per delivered row; zero-row and failed calls are never charged.\n\n"
                "## Quick start (5 minutes)\n\n"
                "1. Select the **OpenData Shop** environment (or keep the collection variables).\n"
                "2. No account yet: in folder 2 send **search_sources (public)** with a site or category word such as `maps`, `jobs` "
                "or `hotels`, then **describe_source (public)** with a site slug to see its inputs, example call and price per row.\n"
                f"3. Get an API key at {SHOP_KEY_URL} (new accounts can claim a US$1 free credit once) and paste it into "
                "`opendataApiKey`.\n"
                "4. In folder 1 open **tools/call run_extraction**, pick a vertical and send it. Each request asks for 3 rows. "
                "Then send **get_account_usage** to see what it cost.\n\n"
                "Every request sends `x-opendata-src: postman` so we can see that you came from Postman. You can delete the header; "
                "nothing else changes.\n\n"
                "## One collection per source\n\n"
                "Every source also has its own collection with a free preview, REST and MCP with an API key, x402 and its "
                "marketplace listings: https://github.com/kaneliu120/opendata-postman-collection/tree/main/collections"
            ),
            "schema": SCHEMA,
        },
        "item": [key_folder, public_folder, x402_folder, discovery_folder],
        "variable": [
            {"key": "aiBaseUrl", "value": "https://ai.opendata.best"},
            {"key": "x402BaseUrl", "value": "https://x402.opendata.best"},
        ],
    }
    environment = {
        "id": _id("environment"),
        "name": "OpenData Shop",
        "values": [
            {"key": "aiBaseUrl", "value": "https://ai.opendata.best", "type": "default", "enabled": True},
            {"key": "x402BaseUrl", "value": "https://x402.opendata.best", "type": "default", "enabled": True},
            {"key": "opendataApiKey", "value": "", "type": "secret", "enabled": True},
            {"key": "jobId", "value": "", "type": "default", "enabled": True},
        ],
        "_postman_variable_scope": "environment",
    }
    return collection, environment


CATALOG = ROOT / "data" / "catalog.json"
SOURCES_DIR = ROOT / "collections"
CATEGORY_NAMES = {"Data": "Data and public records", "Sports": "Sports and odds"}


def _usd(micro: int) -> str:
    return f"US${micro / 1_000_000:.4f}".rstrip("0").rstrip(".")


def _price_range(prices: dict) -> str:
    vals = sorted(set(prices.values()))
    if not vals:
        return ""
    return _usd(vals[0]) if len(vals) == 1 else f"{_usd(vals[0])} to {_usd(vals[-1])}"


def _body(example: dict) -> dict:
    return {"mode": "raw", "raw": json.dumps(example, indent=2, ensure_ascii=False), "options": {"raw": {"language": "json"}}}


def _source_name(src: dict) -> str:
    title = src["title"].strip()
    return title if title.lower().endswith("api") else title + " API"


KEY_REST_TESTS = [
    "pm.test('Authorized (set opendataApiKey)', function () {",
    "  if (pm.response.code === 401) { console.warn('401: set opendataApiKey to an odk_... key from " + SHOP_KEY_URL + "'); }",
    "  pm.expect(pm.response.code).to.be.oneOf([200, 202]);",
    "});",
    "try { const j = pm.response.json().jobId; if (j) { pm.collectionVariables.set('jobId', j); } } catch (e) {}",
]
X402_TESTS = [
    "pm.test('Unpaid call returns the x402 quote (402, nothing charged)', function () {",
    "  pm.expect(pm.response.code).to.eql(402);",
    "  pm.expect(pm.response.json().charged).to.eql(false);",
    "});",
]
RAPID_TESTS = [
    "pm.test('Subscribed on RapidAPI (set rapidApiKey)', function () {",
    "  pm.expect(pm.response.code).to.be.oneOf([200, 202]);",
    "});",
]


def build_source(src: dict) -> dict:
    slug, eps = src["slug"], src["endpoints"]
    sid = lambda name: _id(f"src {slug} {name}")  # noqa: E731
    ch = src["channels"]
    folders = []

    free = []
    for ep in src["previewEndpoints"]:
        free.append({
            "id": sid(f"preview {ep}"), "name": f"Preview sample rows: {ep}",
            "request": {"method": "GET", "header": [SRC_HEADER], "auth": {"type": "noauth"},
                        "url": _url("aiBaseUrl", f"/s/{slug}/v1/{ep}/preview"),
                        "description": "Free fixed sample rows of this endpoint with the account price. No key, nothing charged."},
            "event": _test(["pm.test('200 OK', function () { pm.response.to.have.status(200); });"]),
        })
    free.append({
        "id": sid("openapi"), "name": "OpenAPI document",
        "request": {"method": "GET", "header": [SRC_HEADER], "auth": {"type": "noauth"},
                    "url": _url("aiBaseUrl", f"/s/{slug}/openapi.json"),
                    "description": "Every input of every endpoint, with types and descriptions."},
        "event": _test(["pm.test('200 OK', function () { pm.response.to.have.status(200); });"]),
    })
    folders.append({"id": sid("folder free"), "name": "1. Free: preview and spec (no key)", "auth": {"type": "noauth"},
                    "description": "Look at real sample rows and the full input schema before you pay for anything.", "item": free})

    key_auth = {"type": "bearer", "bearer": [{"key": "token", "value": "{{opendataApiKey}}", "type": "string"}]}
    rest = []
    for ep, e in eps.items():
        rest.append({
            "id": sid(f"rest {ep}"), "name": f"POST /v1/{ep}",
            "request": {"method": "POST", "header": [{"key": "Content-Type", "value": "application/json"}, SRC_HEADER],
                        "body": _body(e["example"]), "url": _url("aiBaseUrl", f"/s/{slug}/v1/{ep}"),
                        "description": (e["description"] or e["summary"]) + "\n\nReturns rows (200), or a `jobId` (202) "
                        "when the job is still running; the job's rows are then read with **GET job results**."},
            "event": _test(KEY_REST_TESTS),
        })
    rest.append({
        "id": sid("rest results"), "name": "GET job results",
        "request": {"method": "GET", "header": [SRC_HEADER], "url": _url("aiBaseUrl", f"/s/{slug}/v1/jobs/{{{{jobId}}}}/results"),
                    "description": "Rows of a job that answered 202. Only rows never delivered before are billed."},
        "event": _test(["pm.test('200 OK', function () { pm.response.to.have.status(200); });"]),
    })
    price = _price_range(src["aiUnitPriceMicrousd"])
    folders.append({
        "id": sid("folder key rest"), "name": "2. With an OpenData API key: REST", "auth": key_auth,
        "description": (f"Billed per delivered row from your OpenData balance{f' ({price} per row)' if price else ''}. "
                        f"Get an API key at {SHOP_KEY_URL}; new accounts can claim a US$1 free credit once at {SHOP_BALANCE_URL}. "
                        "Zero-row, failed and timed-out calls are never charged."),
        "item": rest,
    })

    mcp_path = f"/s/{slug}/mcp"
    mcp = [rpc_item("tools/list", "aiBaseUrl", mcp_path, "tools/list", {}, desc="The tools of this source, one per endpoint.",
                    tests=NEEDS_KEY, auth=True)]
    for ep, e in eps.items():
        tool = f"{slug.replace('-', '_')}__{ep.replace('-', '_')}"
        mcp.append(rpc_item(f"tools/call {tool}", "aiBaseUrl", mcp_path, "tools/call", {"name": tool, "arguments": e["example"]},
                            desc=e["summary"] or e["description"], tests=NEEDS_KEY, auth=True))
    for it in mcp:
        it["id"] = sid("mcp " + it["name"])
    folders.append({
        "id": sid("folder key mcp"), "name": "3. With an OpenData API key: MCP", "auth": key_auth,
        "description": (f"The same source as an MCP server at `{{{{aiBaseUrl}}}}{mcp_path}` (stateless JSON-RPC 2.0) for "
                        "Claude, Cursor and other MCP clients. Same key and per-row billing as folder 2."),
        "item": mcp,
    })

    nxt = 4
    if "x402" in ch:
        xp = _price_range(ch["x402"]["unitPriceMicrousd"])
        items = [{
            "id": sid(f"x402 {ep}"), "name": f"POST /v1/{ep} (x402 quote)",
            "request": {"method": "POST", "header": [{"key": "Content-Type", "value": "application/json"}, SRC_HEADER],
                        "auth": {"type": "noauth"}, "body": _body(e["example"]), "url": _url("x402BaseUrl", f"/s/{slug}/v1/{ep}"),
                        "description": "Sent without payment it returns HTTP 402 with the price quote, and nothing is charged."},
            "event": _test(X402_TESTS),
        } for ep, e in ch["x402"]["endpoints"].items()]
        folders.append({
            "id": sid("folder x402"), "name": f"{nxt}. No account: pay per call over x402", "auth": {"type": "noauth"},
            "description": (f"No account and no key: each call is paid in USDC over x402{f' ({xp} per row)' if xp else ''}. "
                            "Postman cannot sign payments; to finish a paid call use an x402 client (for example the `x402` Python "
                            "SDK or `@x402/fetch`) that signs the quote and resends it as `PAYMENT-SIGNATURE`."),
            "item": items,
        })
        nxt += 1
    if "rapidapi" in ch:
        r = ch["rapidapi"]
        items = [{
            "id": sid(f"rapid {ep}"), "name": f"POST /v1/{ep} (RapidAPI)",
            "request": {"method": "POST", "auth": {"type": "noauth"},
                        "header": [{"key": "Content-Type", "value": "application/json"},
                                   {"key": "X-RapidAPI-Key", "value": "{{rapidApiKey}}"},
                                   {"key": "X-RapidAPI-Host", "value": r["host"]}, SRC_HEADER],
                        "body": _body(e["example"]),
                        "url": {"raw": f"https://{r['host']}/v1/{ep}", "protocol": "https", "host": r["host"].split("."),
                                "path": ["v1", ep]},
                        "description": "Billed by RapidAPI under your RapidAPI plan."},
            "event": _test(RAPID_TESTS),
        } for ep, e in r["endpoints"].items()]
        folders.append({
            "id": sid("folder rapid"), "name": f"{nxt}. Through RapidAPI", "auth": {"type": "noauth"},
            "description": f"Subscribe at {r['listingUrl']}, then put your RapidAPI key in `rapidApiKey`.",
            "item": items,
        })
        nxt += 1

    ways = [
        f"- **Free preview**: `GET {{{{aiBaseUrl}}}}/s/{slug}/v1/<endpoint>/preview`, no key.",
        f"- **OpenData API key**: REST `POST {{{{aiBaseUrl}}}}/s/{slug}/v1/<endpoint>` or MCP `{{{{aiBaseUrl}}}}/s/{slug}/mcp`"
        + (f", {price} per delivered row." if price else "."),
    ]
    if "x402" in ch:
        xp = _price_range(ch["x402"]["unitPriceMicrousd"])
        ways.append(f"- **No account (x402)**: `POST {{{{x402BaseUrl}}}}/s/{slug}/v1/<endpoint>`, paid per call in USDC"
                    + (f", {xp} per row." if xp else "."))
    listings = []
    if "rapidapi" in ch:
        listings.append(f"- RapidAPI: {ch['rapidapi']['listingUrl']}")
    if "apimarket" in ch:
        listings.append(f"- API.market: {ch['apimarket']['listingUrl']} (MCP: `{ch['apimarket']['mcpUrl']}`)")
    if "apihub" in ch:
        listings.append(f"- APIHub gateway OpenAPI: {ch['apihub']['openapiUrl']}")
    if "agensi" in ch:
        listings.append(f"- Agensi OpenAPI: {ch['agensi']['openapiUrl']}")
    ep_lines = [f"- `{ep}`: {e['summary'] or e['description']}" for ep, e in eps.items()]
    desc = "\n".join(
        [src["shortDescription"], ""]
        + ([f"Source site: {src['website']}", ""] if src["website"] else [])
        + ["## Endpoints", ""] + ep_lines
        + ["", "## Ways to call it", ""] + ways
        + (["", "## Also listed on", ""] + listings if listings else [])
        + ["", "## Quick start", "",
           "1. Send a request in folder 1. It is free and shows real rows.",
           f"2. Get an OpenData API key at {SHOP_KEY_URL} (new accounts can claim a US$1 free credit once) and paste it into "
           "`opendataApiKey` (collection variable or the **OpenData Shop** environment).",
           "3. Send a request in folder 2. Each example asks for a few rows only.",
           "",
           "Billing is per delivered row (one row = one entity). Zero-row, failed and timed-out calls are never charged.",
           "",
           "Every request sends `x-opendata-src: postman` so we can see that you came from Postman. You can delete the header; "
           "nothing else changes.",
           "",
           "All sources: https://github.com/kaneliu120/opendata-postman-collection"]
    )
    variables = [
        {"key": "aiBaseUrl", "value": "https://ai.opendata.best"},
        {"key": "x402BaseUrl", "value": "https://x402.opendata.best"},
        {"key": "opendataApiKey", "value": ""},
        {"key": "jobId", "value": ""},
    ]
    if "rapidapi" in ch:
        variables.append({"key": "rapidApiKey", "value": ""})
    return {
        "info": {"_postman_id": sid("collection"), "name": _source_name(src), "description": desc, "schema": SCHEMA},
        "item": folders,
        "variable": variables,
    }


def build_sources() -> list[tuple[dict, dict]]:
    if not CATALOG.is_file():
        return []
    cat = json.loads(CATALOG.read_text(encoding="utf-8"))
    return [(src, build_source(src)) for src in cat["sources"]]


def write_index(built: list[tuple[dict, dict]]) -> None:
    raw = "https://raw.githubusercontent.com/kaneliu120/opendata-postman-collection/main/collections/"
    lines = [
        "# One Postman collection per source",
        "",
        "Each file is a complete Postman collection for one source: a free preview, REST and MCP with an OpenData API key, "
        "keyless x402 where available, and RapidAPI where the source is listed there. Import a file, or paste its raw link into "
        "Postman's Import dialog. Generated by `scripts/build_collection.py` from `data/catalog.json`.",
        "",
        "| Category | Source | Endpoints | Channels | Collection |",
        "|---|---|---|---|---|",
    ]
    for src, coll in sorted(built, key=lambda t: (CATEGORY_NAMES.get(t[0]["category"], t[0]["category"]), t[1]["info"]["name"].lower())):
        chans = ["key REST", "key MCP"] + [c for c in ("x402", "rapidapi", "apimarket", "apihub", "agensi") if c in src["channels"]]
        lines.append(
            f"| {CATEGORY_NAMES.get(src['category'], src['category'])} | {coll['info']['name']} | "
            f"{', '.join('`' + e + '`' for e in src['endpoints'])} | {', '.join(chans)} | "
            f"[{src['slug']}.postman_collection.json]({raw}{src['slug']}.postman_collection.json) |"
        )
    (SOURCES_DIR / "README.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    collection, environment = build()
    (ROOT / "opendata-best.postman_collection.json").write_text(json.dumps(collection, indent=2, ensure_ascii=False) + "\n")
    (ROOT / "opendata-best.postman_environment.json").write_text(json.dumps(environment, indent=2) + "\n")
    built = build_sources()
    if built:
        SOURCES_DIR.mkdir(exist_ok=True)
        keep = {f"{src['slug']}.postman_collection.json" for src, _ in built}
        for old in SOURCES_DIR.glob("*.postman_collection.json"):
            if old.name not in keep:
                old.unlink()
        for src, coll in built:
            (SOURCES_DIR / f"{src['slug']}.postman_collection.json").write_text(
                json.dumps(coll, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        write_index(built)
    print(f"wrote collection, environment and {len(built)} per-source collections")


if __name__ == "__main__":
    main()
