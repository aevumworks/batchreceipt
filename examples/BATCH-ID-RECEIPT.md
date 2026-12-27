# Reconcile asynchronous Batch results by request identity

The [OpenAI Batch guide](https://developers.openai.com/api/docs/guides/batch)
specifies unique request `custom_id` values, explains that results need
not arrive in request order, and identifies a separate error file for
failed requests. A line count alone cannot establish which requests
have a result.

## Try the complete local workflow in one command

From a source checkout (not the older beta.2 zipapp), Python 3.10+
with no installed dependencies, network, or API key:

```sh
python -S -B -m examples.try_batch_recovery
```

The demo creates fictional requests and results in a temporary folder,
accepts a full stream, refuses short and interrupted streams, selects
one original request row for review, refuses a same-count wrong
recovered ID, assembles exactly three correct results, and verifies
that an existing destination cannot be overwritten. It never submits
a request and all input files stay intact.

This local-only example reads the already downloaded JSONL files. For
example, from the source checkout:

```sh
python -m examples.batch_id_receipt requests.jsonl --output results.jsonl --errors errors.jsonl
```

Either result file can be omitted when unavailable. The report distinguishes
unobserved IDs, duplicates (including across result and error files),
unexpected IDs, unique successful HTTP envelopes and unique IDs recorded in
the caller-designated error file. It only considers an output successful
when the envelope explicitly has null error and an integer 2xx status.
Other output envelopes are marked unclassified. The error-file column
indicates membership, not validation of error contents. It does not
inspect model answers or verify a remote batch's status, provenance,
billing or endpoint-specific completion. No retry or API call occurs.
Keep returned custom IDs private if they contain sensitive information.

Exit 0 means all specified requests have unique successful envelopes;
1 means otherwise (including accounted-for recorded failures); 2 means
the inputs could not be parsed or read. `accounted` means every
expected ID is represented once, no extraneous or unclassified results;
`all_succeeded` additionally requires successful HTTP envelopes for
every request.

## Generated offline cases

| Request IDs | Observations | Count-only check | Reconciliation |
| --- | --- | --- | --- |
| a, b, c | c, a, b successes | Pass | All accounted, all succeeded |
| a, b, c | c, a successes; b in error file | Count can match | All accounted, b recorded failure |
| a, b, c | a, a, x successes | Pass | Duplicate a, unobserved b/c, unexpected x |
| a, b, c | a also in error file; b HTTP 429; c success | Not sufficient | Ambiguous a, unclassified b, c succeeded |

The tests exercise the actual local CLI, original files intact, and
the existing JSONL structural validator, which correctly accepts the
three valid records in the third case. These are synthetic fixtures,
not API observations or a fault in the Batch service.

## Optional: require completion for Responses requests

HTTP success and endpoint completion are separate. The official
[Responses Python SDK type](https://github.com/openai/openai-python/blob/main/src/openai/types/responses/response.py)
(blob `fdf7a7c557c99cce108cda2862fda5081ac79a39` at inspection)
lists response states including `completed` and `incomplete`.

If every original request explicitly uses `/v1/responses` and the
delivery contract requires a completed response, opt in:

```sh
python -m examples.batch_id_receipt requests.jsonl --output results.jsonl --require-responses-completed
```

The strict mode additionally requires the successful envelope's
`response.body.status` to equal `completed`. Missing or different body
states appear under `responses_not_completed`; ID accounting remains
independent. Requests to other endpoints are rejected in this mode.
In the local synthetic control, three unique 200/null-error envelopes
with body statuses completed, incomplete, and null pass the default
HTTP-level check. The strict check accepts only the completed one and
returns exit 1. This tests the local contract, not a claim that the
service produced those particular envelopes. It still does not assess
answer correctness, retrieve remote state, or rerun requests.

## Local maximum-count replay

The official Batch guide lists a per-batch limit of 50,000 requests.
To establish a bounded practical workload rather than extrapolate the
three-record tests, this replay generates 50,000 fictional requests
and exercises the actual local receipt CLI, with three complete files
or file sets. No request is submitted to a service.

```sh
python -m examples.batch_id_scale_replay
```

Actual Python 3.12 local run with strict Responses completion enabled:

| Generated case | Rows observed | Accepted successful envelopes | Accounted | Exit | CLI wall time |
| --- | ---: | ---: | --- | ---: | ---: |
| Reverse-order results | 50,000 | 50,000 | Yes | 0 | 0.658 s |
| Same count, duplicate and unexpected replace two IDs | 50,000 | 49,997 | No | 1 | 0.658 s |
| Two recorded failures and one incomplete response | 50,000 | 49,997 | Yes | 1 | 0.812 s |

The incorrect-ID case precisely identifies two unobserved requests,
one duplicated request and one unexpected ID. The mixed case identifies
two failures and one incomplete body state. The timing includes local
process launch, reading, reconciliation and JSON result serialization;
not the creation of input files, network, model inference, or realistic
large response bodies. It is a single controlled local run, not a
throughput guarantee for full-size paid batches. A small-count replay
is part of the regression suite.

## Publish a streamed result only after complete reconciliation

[OpenAI Python issue #2959](https://github.com/openai/openai-python/issues/2959)
describes interrupted large result downloads. A separate local question:
what remains at a path after a streaming write fails, and can a successful
HTTP transfer still deliver the wrong request roster?

With the actual OpenAI Python 3.76.1 SDK and HTTPX2 2.18.2 against a
fictional loopback server, each direct streaming call began with an
existing 204-byte valid result. A premature socket close left just 68
bytes at that path; the SDK raised RemoteProtocolError as expected.
An honestly framed short 200 body returned normally with one valid
record, and an equal-byte-count wrong-ID body also returned normally.
Neither reconciled against the approved three-request roster.

| Local HTTP fixture | SDK direct write | Existing full result retained | Guarded new path |
|---|---|---|---|
| Complete, correct roster | success | yes (identical bytes) | published |
| Premature close | RemoteProtocolError | no | absent |
| Short but accurate Content-Length | success | no | absent |
| Same length, duplicate/wrong IDs | success | no | absent |

These are controlled local fixtures, not an OpenAI service measurement
or evidence of the reported 200 MB threshold. The SDK writes to a caller
supplied path; preserving prior artifacts is the caller's responsibility.

`examples.batch_download_gate.receive` accepts a bytes iterator and an
independently retained SHA-256 of the original request JSONL. It stages
the exact stream in a private temporary sibling directory, reconciles
against a pinned snapshot, and creates a **new** output path using an
exclusive same-filesystem hard link only when all requested HTTP
success envelopes match. It refuses an existing path, even if created
during receipt, and propagates stream errors without publishing.
Optionally require Responses completion as above. No API call, retry or
remote-state verification is built into the helper. It is a conservative
all-success gate, not a tool for publishing mixed failure files. It
requires a trusted quiet destination directory with hard-link support;
not a crash-durability or adversarial filesystem guarantee. Limits:
64 MiB request snapshot, 512 MiB result by default; smaller caller
limits are supported.

A caller with its own authorized SDK response can pass its
`response.iter_bytes()` iterator and a new destination. No credentials
are needed for the reproducible fictional test:

```sh
python -B -m unittest examples.test_batch_download_gate -v
# Optional native replay with the pinned SDK installed:
python -B -m examples.batch_download_native_replay
```

[Recorded native results](batch-download-observed.json).

## Select exact original request rows for review, not automatic retries

After a partially recovered download it is tempting to send the entire
batch again. The local selector below uses independently pinned bytes
of the original request file and each observed result/error file instead.
Choose which evidence classes to extract explicitly.

```sh
python -S -B -m examples.batch_candidate_selection requests.jsonl \
  --require-requests-sha256 REQUEST_HASH \
  --output recovered.jsonl --require-output-sha256 OUTPUT_HASH \
  --reason unobserved --out candidates.jsonl
```

Optional classes: `recorded_failures` (membership in the designated
error file, not evidence of retryability), and `responses_not_completed`
with `--require-responses-completed`. Include an error file with
`--errors` and its independent `--require-errors-sha256` if applicable.
No selection occurs if duplicate, unexpected, or unclassified result IDs
make the roster ambiguous. Explicitly omitted output/error files are
not assumed empty; at least one observed file is required. The helper
never rewrites request bodies, IDs, numeric spelling or LF/CRLF. It
preserves original request row order and exact bytes; the new file
is created exclusively on a trusted, quiet, hard-link-capable
filesystem only after validation. Existing files remain intact.
Limits: 64 MiB request snapshot and 512 MiB per observed result file.

Exit 0: unambiguous selection (possibly empty, in which case no file);
1: ambiguous evidence; 2: invalid or unavailable sources. A receipt
includes the selected digest, IDs and `retry_authorized: false`.
Unobserved means not seen in the provided local files, **not that a
remote request was never processed, billed, or completed**. Investigate
and independently approve before any retry. This example makes no
network requests and never submits or resubmits anything.

Tests exercise actual CLI byte preservation (CRLF, Unicode and a
large integer), wrong pins, ambiguous/empty inputs and a 50,000-request
fictional roster with reversed result order and three unobserved IDs.
The exact three original request rows are selected; no service used.

```sh
python -B -m unittest examples.test_batch_candidate_selection -v
```

## Assemble a complete delivery without replacing original successes

Once separately obtained missing results are available, a second
independent local gate verifies the original request and result files,
the candidate request file and the recovered result file. This narrower
assembly supports only an unambiguous subset of originally successful
outputs plus **missing** IDs. It refuses prior failed/incomplete or
ambiguous rows rather than replace them. The selected request file must
be the exact original byte subset of those missing IDs; even a changed
numeric token with identical `custom_id` is rejected. The recovered
file must contain exactly one successful envelope for each selected ID
and no extra/duplicate IDs, with optional Responses completion checks.

```sh
python -S -B -m examples.batch_recovered_assembly \
  --requests requests.jsonl --require-requests-sha256 REQUEST_HASH \
  --original original.jsonl --require-original-sha256 ORIGINAL_HASH \
  --candidates candidates.jsonl --require-candidates-sha256 CANDIDATE_HASH \
  --recovered recovered.jsonl --require-recovered-sha256 RECOVERED_HASH \
  --out complete.jsonl
```

All four digests must be independently retained. The output is
assembled in original request order, retaining each source row's bytes
(and adding LF if a source's final row lacks a terminator). A final
independent reconciliation must pass before an exclusive hard-link
publication to a new destination. Existing files never change. Use a
trusted, quiet destination with hard-link support; the same bounded
source snapshots apply, with a 512 MiB assembled result ceiling. This
does not validate answer content, prove provenance or whether previous
requests were charged, or authorize remote work. It never calls an API.

Exit 0: new full delivery; 1: insufficient/ambiguous evidence; 2:
invalid inputs or unavailable filesystem. Actual CLI tests reject a
same-ID modified candidate request, recovered overlap/duplicates and
incomplete body states, preserve all source files, and accept a correct
missing-only delivery. A fictional 50,000-request scale test verifies
49,997 original and 3 recovered successes independently; output exactly
matches all 50,000 rows in original request order. No inference or
remote submission.

```sh
python -B -m unittest examples.test_batch_recovered_assembly -v
```
