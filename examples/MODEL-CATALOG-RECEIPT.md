# Verify the observed catalog before extracting model names

[Gemini API CLI issue #318](https://github.com/google-gemini/gemini-api-cli/issues/318)
describes discovery missing models beyond the first page. The command's
JSON output for `--all` is newline-delimited page objects. A parseable
first page is not evidence that a full listing completed, and projecting
only names can erase continuation evidence.

For an existing local, authorized CLI workflow, retain the original
unprojected page output and its process exit code. This example performs
no model requests and needs only Python's standard library.

```sh
# catalog.ndjson = captured raw models list --all --output-format json
# producer_status = actual saved process exit code, not a guessed zero
python examples/model_catalog_receipt.py catalog.ndjson --producer-exit "$producer_status"
python examples/model_catalog_receipt.py catalog.ndjson --producer-exit "$producer_status" --names
```

The first command reports counts and reason codes. The second produces
a JSON array of observed names **only** on success; on failure it leaves
stdout empty and reports evidence to stderr. Exit 0 means the observed
output has a terminal page, no repeated continuation or names, a valid
unprojected schema, and producer exit 0. Exit 1 means review; exit 2
means unsupported/invalid input. Empty pages with a continuation are
allowed; pages after a terminal are refused. Each nonblank line must
contain one JSON page object with a models array, nonblank names and an
optional string nextPageToken. Omitted or empty string continuation is
terminal for this particular output contract. Do not use this validator
for an arbitrary API, a `--jq` projection, or another CLI output format.
The raw catalog and successful array may contain private model IDs.

This is deliberately a check on *emitted page evidence*. It does not
observe requests, establish that the first requested page was the initial
page, prove the server disclosed every model, authenticate response
contents, or authorize model use. Keep the original output and exit
code from the same trusted run. For an independently captured request
chain, use the [separate pagination receipt](PAGINATION-RECEIPT.md).

## Actual CLI, offline fixtures

The official Linux x86_64 v0.8.0 binary (release tar SHA-256
`a16d6f0ce354afb81507a074a2f18434fab9680a348b9a067ae48b771048116e`)
was run against an isolated loopback server and synthetic model names.
No real credentials, catalog, model or paid API was used.

```sh
python -m examples.model_catalog_cli_replay /path/to/extracted/gemini-api
python -m unittest discover -s examples -p test_model_catalog_receipt.py -v
```

The replay checks the binary SHA before starting it and records actual
request counts and CLI exit status. It tests nine output cases against
the validator:

| Fixture | CLI exit | Requests | Receipt exit |
| --- | ---: | ---: | ---: |
| Default raw page | 0 | 1 | 1 |
| --all raw pages | 0 | 2 | 0 |
| Default names projection | 0 | 1 | 2 |
| --all names projection | 0 | 2 | 2 |
| Explicit bounded names projection | 0 | 1 | 2 |
| Explicit bounded raw page | 0 | 1 | 1 |
| Empty intermediate page, followed by final page | 0 | 3 | 0 |
| Repeated continuation | 1 | 2 | 1 |
| HTTP 400 on second page, valid first-page stdout | 2 | 2 | 1 |

The two successful receipts project all three synthetic names; the
others withhold the projection. Explicit bounded output and `--jq` are
not CLI errors: they simply do not fulfill this read-only receipt's
full-catalog, unprojected-input contract. The fixture is not a claim
about a live Gemini account or the availability of particular models.
