# Reconcile asynchronous Batch results by request identity

The [OpenAI Batch guide](https://developers.openai.com/api/docs/guides/batch)
specifies unique request `custom_id` values, explains that results need
not arrive in request order, and identifies a separate error file for
failed requests. A line count alone cannot establish which requests
have a result.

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
