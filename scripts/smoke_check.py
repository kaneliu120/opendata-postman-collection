#!/usr/bin/env python3
"""Run every request in the collection against the live API and check the expected status.

Without OPENDATA_API_KEY the API-key folder must answer 401 with a Bearer challenge;
with it, those requests must answer 200 (this spends a few cents of your OpenData balance).
Usage: python3 scripts/smoke_check.py
       python3 scripts/smoke_check.py --sources [slug ...]   # per-source collections, no key needed

Per-source mode expects: folder 1 (preview, OpenAPI) 200; API-key folders 401 with a Bearer challenge;
x402 folders 402 with charged=false; RapidAPI folders 401/403 without a RapidAPI key. It paces the free
preview (30/min) and the 402 probes (60/min) and retries a 429 after Retry-After.
"""
from __future__ import annotations

import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _fetch(url: str, *, method: str, headers: dict, data: bytes | None):
    for attempt in range(4):
        r = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(r, timeout=120) as resp:
                return resp.status, resp.headers, resp.read()
        except urllib.error.HTTPError as e:
            if e.code == 429 and attempt < 3:
                time.sleep(min(90, int(e.headers.get("Retry-After") or 30)) + 1)
                continue
            return e.code, e.headers, e.read()
        except (urllib.error.URLError, TimeoutError) as e:
            if attempt < 3:
                time.sleep(5)
                continue
            return 0, {}, str(e).encode()
    return 0, {}, b""


def check_sources(slugs: list[str]) -> int:
    files = sorted((ROOT / "collections").glob("*.postman_collection.json"))
    if slugs:
        files = [f for f in files if f.name.split(".")[0] in slugs]
    gap = {"preview": 2.2, "402": 1.1}
    last = {"preview": 0.0, "402": 0.0}
    fails = total = 0
    for f in files:
        c = json.loads(f.read_text())
        var = {v["key"]: v["value"] for v in c.get("variable", [])}
        for folder in c["item"]:
            for it in folder["item"]:
                req = it["request"]
                url = req["url"]["raw"]
                if "{{jobId}}" in url:
                    continue
                for k, v in var.items():
                    url = url.replace("{{" + k + "}}", v)
                headers = {h["key"]: h["value"] for h in req.get("header", []) if "{{" not in h["value"]}
                name = folder["name"]
                if name.startswith("1."):
                    want, kind = (200,), "preview" if url.endswith("/preview") else ""
                elif "API key" in name:
                    want, kind = (401,), ""
                elif "x402" in name:
                    want, kind = (402,), "402"
                elif "RapidAPI" in name:
                    want, kind = (401, 403), ""
                else:
                    continue
                if kind:
                    wait = last[kind] + gap[kind] - time.monotonic()
                    if wait > 0:
                        time.sleep(wait)
                    last[kind] = time.monotonic()
                data = req["body"]["raw"].encode() if req.get("body") else None
                code, hdrs, body = _fetch(url, method=req["method"], headers=headers, data=data)
                ok = code in want
                if ok and code == 401 and "API key" in name:
                    ok = (hdrs.get("WWW-Authenticate") or "").startswith("Bearer")
                if ok and code == 402:
                    try:
                        ok = json.loads(body).get("charged") is False
                    except ValueError:
                        ok = False
                total += 1
                fails += not ok
                if not ok:
                    print(f"FAIL  {code} (want {'/'.join(map(str, want))})  {c['info']['name']} / {it['name']}  {url}  {body[:200]!r}")
        print(f"done  {f.name}", flush=True)
    print(f"{total - fails}/{total} per-source requests behaved as expected")
    return 1 if fails else 0


if len(sys.argv) > 1 and sys.argv[1] == "--sources":
    sys.exit(check_sources(sys.argv[2:]))

coll = json.loads((ROOT / "opendata-best.postman_collection.json").read_text())
env = {v["key"]: v["value"] for v in json.loads((ROOT / "opendata-best.postman_environment.json").read_text())["values"]}
key = os.environ.get("OPENDATA_API_KEY", "")
env["opendataApiKey"] = key


def sub(s: str) -> str:
    for k, v in env.items():
        s = s.replace("{{" + k + "}}", v)
    return s


def walk(items, folder, inherited_auth):
    for it in items:
        auth = it.get("auth", inherited_auth)
        if "item" in it:
            yield from walk(it["item"], folder or it["name"], auth)
        else:
            yield folder, it, it["request"].get("auth", auth)


failures = count = 0
for folder, it, auth in walk(coll["item"], None, None):
    req = it["request"]
    raw = req.get("body", {}).get("raw", "")
    if "{{jobId}}" in raw and not env.get("jobId"):
        print(f"SKIP  {folder} / {it['name']} (needs a jobId from run_extraction)")
        continue
    if folder.startswith("1."):
        expected = 200 if key else 401
    elif folder.startswith("3.") and req["method"] == "POST":
        expected = 402
    else:
        expected = 200
    headers = {h["key"]: sub(h["value"]) for h in req.get("header", [])}
    if auth and auth.get("type") == "bearer" and key:
        headers["Authorization"] = "Bearer " + key
    data = sub(raw).encode() if req.get("body") else None
    r = urllib.request.Request(sub(req["url"]["raw"]), data=data, headers=headers, method=req["method"])
    try:
        with urllib.request.urlopen(r, timeout=120) as resp:
            code, hdrs, body = resp.status, resp.headers, resp.read()
    except urllib.error.HTTPError as e:
        code, hdrs, body = e.code, e.headers, e.read()
    ok = code == expected
    if ok and expected == 402:
        ok = bool(hdrs.get("PAYMENT-REQUIRED")) and json.loads(body).get("charged") is False
    if ok and expected == 401:
        ok = (hdrs.get("WWW-Authenticate") or "").startswith("Bearer")
    if ok and expected == 200 and folder.startswith(("1.", "2.")):
        payload = json.loads(body)
        ok = "result" in payload
        if ok and key and "run_extraction" in raw:
            try:
                env["jobId"] = json.loads(payload["result"]["content"][0]["text"]).get("jobId") or env.get("jobId", "")
            except (KeyError, ValueError, IndexError):
                pass
    count += 1
    failures += not ok
    print(f"{'OK  ' if ok else 'FAIL'}  {code} (want {expected})  {folder} / {it['name']}")
print(f"{count - failures}/{count} requests behaved as expected")
sys.exit(1 if failures else 0)
