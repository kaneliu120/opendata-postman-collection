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
                "name": "tools/call run_extraction (11 verticals)",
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
                "nothing else changes."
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


def main() -> None:
    collection, environment = build()
    (ROOT / "opendata-best.postman_collection.json").write_text(json.dumps(collection, indent=2, ensure_ascii=False) + "\n")
    (ROOT / "opendata-best.postman_environment.json").write_text(json.dumps(environment, indent=2) + "\n")
    print("wrote collection and environment")


if __name__ == "__main__":
    main()
