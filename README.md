# OpenData Best Postman Collection

[![GitHub Wiki](https://img.shields.io/badge/docs-GitHub%20Wiki-0969da)](https://github.com/kaneliu120/opendata-postman-collection/wiki) [![Ask DeepWiki](https://deepwiki.com/badge.svg)](https://deepwiki.com/kaneliu120/opendata-postman-collection)

**All 127 Actors and Workers on every channel:** [docs/ACTORS_AND_CHANNELS.md](docs/ACTORS_AND_CHANNELS.md) · [Apify Store](https://apify.com/lentic_clockss) · [API.market store](https://api.market/store/opendata-best) · [Actor wiki directory](https://kaneliu120.github.io/wiki/apify-actors/)

A Postman Collection (v2.1) for the [OpenData Best](https://ai.opendata.best) web data API. It covers real-time structured public web data in 11 verticals: local businesses, jobs, eCommerce, real estate, travel, events and tickets, reviews, social and community, mobile apps, B2B suppliers, and food delivery.

There are three ways in, and the collection has a folder for each:

| Folder | Endpoint | Auth | Billing |
| --- | --- | --- | --- |
| 1. MCP with API key | `POST https://ai.opendata.best/mcp` | `Authorization: Bearer odk_...` | Per delivered row from your prepaid account |
| 2. AI free trial | `POST https://ai.opendata.best/public/mcp` | None | Free: browse every source, and small trial runs on a few (at most 5 rows per call, 10 rows and 3 runs a day) |
| 3. Keyless REST over x402 | `POST https://x402.opendata.best/s/<site>/v1/<endpoint>` | None | Per call in USDC over [x402](https://x402.org) |

Folder 4 holds the discovery documents: OpenAPI, A2A agent card, MCP server card, `/.well-known/x402` and `llms.txt`.

Zero-row results, input errors, source errors and timeouts are never charged. If a job stops partway, you pay only for the rows already delivered.

## Import

1. In Postman choose **Import**, then **Link**, and paste:
   - `https://raw.githubusercontent.com/kaneliu120/opendata-postman-collection/main/opendata-best.postman_collection.json`
   - `https://raw.githubusercontent.com/kaneliu120/opendata-postman-collection/main/opendata-best.postman_environment.json`
2. Select the **OpenData Best** environment.
3. Get an API key at <https://shop.opendata.best/pages/account/ai> (new accounts can claim a US$1 free credit once at <https://shop.opendata.best/pages/account/balance>) and paste it into the `opendataApiKey` environment variable (type: secret).

You can also download the two JSON files and import them as files.

## Folder 1: MCP with an API key

`/mcp` is a stateless MCP endpoint (Streamable HTTP) that takes plain JSON-RPC 2.0 POSTs, so every request works on its own:

- `initialize` and `tools/list`
- `tools/call` with `search_sources` and `describe_source` (free)
- `tools/call` with `run_extraction`, one request per vertical, each with `maxResults: 3`. Each run stores its `jobId` in the environment.
- `tools/call` with `get_job_results`, which reads further rows. Only rows not delivered before are billed.
- `tools/call` with `get_account_usage`, which shows the balance and recent usage

Without a key, these requests return `401` with a `WWW-Authenticate: Bearer` challenge.

## Folder 3: keyless REST over x402

Sent from Postman, these requests return `402 Payment Required` with the price quote in the `PAYMENT-REQUIRED` header and in the JSON body. Nothing is charged. Postman cannot sign x402 payments. To complete a paid call, use an x402 client such as the [`x402` Python SDK](https://pypi.org/project/x402/) or `@x402/fetch`, which signs the quote and resends it as `PAYMENT-SIGNATURE`. API keys are not accepted on these REST routes.

## Command line (Newman)

```bash
npx newman run opendata-best.postman_collection.json \
  -e opendata-best.postman_environment.json \
  --env-var opendataApiKey=odk_your_key
```

## Development

The JSON files are generated. To change them, edit `scripts/build_collection.py` and run it:

```bash
python3 scripts/build_collection.py
python3 scripts/smoke_check.py                              # live check without a key
OPENDATA_API_KEY=odk_... python3 scripts/smoke_check.py     # live check with a key (spends a few cents)
```

## Links

- API key and account: <https://shop.opendata.best/pages/account/ai>
- OpenAPI: <https://ai.opendata.best/openapi.json> and <https://x402.opendata.best/openapi.json>
- MCP server card: <https://ai.opendata.best/.well-known/mcp/server-card.json>
- Contact: ops@opendata.best

## License

MIT
