# OpenData Shop Postman Collection

[![GitHub Wiki](https://img.shields.io/badge/docs-GitHub%20Wiki-0969da)](https://github.com/kaneliu120/opendata-postman-collection/wiki) [![Ask DeepWiki](https://deepwiki.com/badge.svg)](https://deepwiki.com/kaneliu120/opendata-postman-collection)

**All Actors and Workers on every channel:** [docs/ACTORS_AND_CHANNELS.md](docs/ACTORS_AND_CHANNELS.md) · [Apify Store](https://apify.com/lentic_clockss) · [API.market store](https://api.market/store/opendata-best) · [Actor wiki directory](https://kaneliu120.github.io/wiki/apify-actors/)

A Postman Collection (v2.1) for the [OpenData Shop](https://ai.opendata.best) web data API. The API serves real-time structured public web data from 200+ sources in many categories; the live list is at <https://ai.opendata.best/packs>. This collection has ready requests for 11 of them: local businesses, jobs, eCommerce, real estate, travel, events and tickets, reviews, social and community, mobile apps, B2B suppliers, and food delivery.

There are three ways in, and the collection has a folder for each:

| Folder | Endpoint | Auth | Billing |
| --- | --- | --- | --- |
| 1. MCP with API key | `POST https://ai.opendata.best/mcp` | `Authorization: Bearer odk_...` | Per delivered row from your prepaid account |
| 2. AI free trial | `POST https://ai.opendata.best/public/mcp` | None | Free: browse every source, and small trial runs on a few (at most 5 rows per call, 10 rows and 3 runs a day) |
| 3. Keyless REST over x402 | `POST https://x402.opendata.best/s/<site>/v1/<endpoint>` | None | Per call in USDC over [x402](https://x402.org) |

Folder 4 holds the discovery documents: OpenAPI, A2A agent card, MCP server card, `/.well-known/x402` and `llms.txt`.

Zero-row results, input errors, source errors and timeouts are never charged. If a job stops partway, you pay only for the rows already delivered.

## Quick start (5 minutes)

1. **Import (1 minute).** In Postman choose **Import**, then **Link**, paste the collection link and the environment link from [Import](#import), and select the **OpenData Shop** environment.
2. **Look around without an account (1 minute).** Open folder 2 and send **search_sources (public)**. Change `query` to a site or category word such as `maps`, `jobs` or `hotels`. Then send **describe_source (public)** with a site slug from the results to see its inputs, an example call and the price per row. The full source list is whatever `search_sources` returns, so it never goes out of date.
3. **Get an API key (2 minutes).** Sign in at <https://shop.opendata.best/pages/account/ai?utm_source=github&utm_medium=postman-collection>, create a key and paste it into the `opendataApiKey` environment variable. New accounts can claim a US$1 free credit once at <https://shop.opendata.best/pages/account/balance?utm_source=github&utm_medium=postman-collection>.
4. **Get your first rows (1 minute).** In folder 1 open **tools/call run_extraction (11 example verticals)**, pick one and send it. Each request asks for 3 rows. Send **tools/call get_account_usage** to see what it cost.

Every request in the collection sends the header `x-opendata-src: postman`, which tells OpenData that the call came from this collection. It changes nothing else, and you can delete it.

## Import

1. In Postman choose **Import**, then **Link**, and paste:
   - `https://raw.githubusercontent.com/kaneliu120/opendata-postman-collection/main/opendata-best.postman_collection.json`
   - `https://raw.githubusercontent.com/kaneliu120/opendata-postman-collection/main/opendata-best.postman_environment.json`
2. Select the **OpenData Shop** environment.
3. Get an API key at <https://shop.opendata.best/pages/account/ai?utm_source=github&utm_medium=postman-collection> (new accounts can claim a US$1 free credit once at <https://shop.opendata.best/pages/account/balance?utm_source=github&utm_medium=postman-collection>) and paste it into the `opendataApiKey` environment variable (type: secret).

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

## One collection per source

Every source also has its own collection in [collections/](collections/README.md), one file per source. Each one has:

1. **Free preview and spec**: sample rows and the OpenAPI document, no key.
2. **REST with an OpenData API key**: `POST https://ai.opendata.best/s/<site>/v1/<endpoint>`.
3. **MCP with an OpenData API key**: `https://ai.opendata.best/s/<site>/mcp`, one tool per endpoint.
4. **Keyless x402** where the source is on x402, and **RapidAPI** where it is listed there.

Its description links the source's other listings (RapidAPI, API.market, APIHub, Agensi). Import a file the same way as above, with its raw link from the [index](collections/README.md).

## Command line (Newman)

```bash
npx newman run opendata-best.postman_collection.json \
  -e opendata-best.postman_environment.json \
  --env-var opendataApiKey=odk_your_key
```

## Development

The JSON files are generated. To change them, edit `scripts/build_collection.py` and run it. The per-source collections come from `data/catalog.json`, which `scripts/export_catalog.py` exports from the gateway configuration:

```bash
python3 scripts/export_catalog.py --channel-edge /path/to/channel-edge   # maintainers only
python3 scripts/build_collection.py
python3 scripts/smoke_check.py                              # live check without a key
OPENDATA_API_KEY=odk_... python3 scripts/smoke_check.py     # live check with a key (spends a few cents)
python3 scripts/smoke_check.py --sources                    # live check of every per-source collection, no key
```

## Links

- API key and account: <https://shop.opendata.best/pages/account/ai?utm_source=github&utm_medium=postman-collection>
- OpenAPI: <https://ai.opendata.best/openapi.json> and <https://x402.opendata.best/openapi.json>
- MCP server card: <https://ai.opendata.best/.well-known/mcp/server-card.json>
- Contact: ops@opendata.best

## License

MIT
