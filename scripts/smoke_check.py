#!/usr/bin/env python3
"""Run every request in the collection against the live API and check the expected status.

Without OPENDATA_API_KEY the API-key folder must answer 401 with a Bearer challenge;
with it, those requests must answer 200 (this spends a few cents of your OpenData balance).
Usage: python3 scripts/smoke_check.py
"""
from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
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
