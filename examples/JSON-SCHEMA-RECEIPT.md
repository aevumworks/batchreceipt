# A parseable JSON artifact may still reject the declared schema

BatchReceipt's `json` artifact kind checks JSON syntax and optional input ID, not an application schema. Use this separate local example if a trusted producer contract distinguishes an omitted property from a property whose value is `null`.

A real motivating case is [OpenAI Node #3364](https://github.com/openai/openai-node/issues/3364), reported by another contributor. At public commit `75d5c9d3d240e3480be6fdd25d56401489d1e3e0`, the OpenAPI 3.1 specification contains an optional `top_logprobs` property that accepts null in `ModelResponseProperties` but not in the inline branch of `CreateModelResponseProperties.allOf`. We independently extracted those two property constraints and evaluated their intersection with PyYAML 6.0.3 and jsonschema 4.26.0. The projected object accepts omission, 0 and 20; rejects null and 21. This projection is not full request validation, does not establish server behavior, and is not a second issue report. The SDK annotations in that revision allow `number | null`.

For a trusted, local inline JSON Schema Draft 2020-12 file and a JSON artifact:

```sh
python -m pip install jsonschema==4.26.0
python -m examples.json_schema_receipt schema.json artifact.json
```

Exit 0 means schema validation passed; 1 means a declared constraint failed; 2 means the inputs could not be reviewed. This example rejects schema references and does not allow remote resolution. It reports only the first failing keyword, not the actual value. It is capped at 1 MiB per file, rejects nonfinite decoded numbers, uses the existing strict JSON parser, and does not check optional format annotations by default or promise exact decimal arithmetic. It is not a sandbox for untrusted schemas, nor can it infer business semantics or prove provenance.

The real local regression uses a fictional `limit` field with intersecting nullable/nonnullable constraints: omission passes, null fails, boundary 0/20 pass, 21 fails. A genuine BatchReceipt invocation accepts the syntactically valid null artifact, while the separate schema check exits 1 and leaves the artifact unchanged. Run `python -m unittest discover -s examples -p test_json_schema_receipt.py -v`.

## Optional format assertions with an availability check

The [jsonschema documentation](https://python-jsonschema.readthedocs.io/en/stable/validate/)
explains that formats are informational by default and a checker
does not reject an unknown format. Some known formats require
optional dependencies. A green validation result therefore does
not by itself prove a format was checked.

```sh
python -m examples.json_schema_receipt schema.json artifact.json --assert-formats
```

This opt-in mode requires every format in the recognized Draft
2020-12 validation subschemas to be among date, date-time, time,
uuid, ipv4 or ipv6 and to have a registered checker for the
installed library. Unavailable or unsupported formats return
exit 2, even if a given branch is not selected by the artifact.
Normal validation semantics (including type and combinators)
still apply. Add an explicit string type when required. The mode
does not inspect annotation example values as schemas, resolve
references, validate embedded content schemas, or establish
business validity. The default behavior is unchanged.

Actual jsonschema 4.26.0 local results:

| Input / format | Default | Direct format checker | Opt-in receipt |
|---|---|---|---|
| 2026-02-30 / date | valid | invalid | invalid |
| 2026-02-28 / date | valid | valid | valid |
| wrong / uuid | valid | invalid | invalid |
| 192.0.2.999 / ipv4 | valid | invalid | invalid |
| timestamp without timezone / date-time | valid | valid (checker absent) | unavailable |
| x / invented format | valid | valid | unavailable |

With the optional `jsonschema[format-nongpl]==4.26.0` dependencies
installed separately, the missing date-time checker became
available: 2026-02-28T17:00:00 was rejected, and
2026-02-28T17:00:00Z passed. These are actual local fixture
results, not claims of full format-validator conformance.

The focused suite includes actual CLI exits 0/1/2, checking
annotation values, nested formats, and missing checker state.
