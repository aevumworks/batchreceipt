# A parseable JSON artifact may still reject the declared schema

BatchReceipt's `json` artifact kind checks JSON syntax and optional input ID, not an application schema. Use this separate local example if a trusted producer contract distinguishes an omitted property from a property whose value is `null`.

A real motivating case is [OpenAI Node #3364](https://github.com/openai/openai-node/issues/3364), reported by another contributor. At public commit `75d5c9d3d240e3480be6fdd25d56401489d1e3e0`, the OpenAPI 3.1 specification contains an optional `top_logprobs` property that accepts null in `ModelResponseProperties` but not in the inline branch of `CreateModelResponseProperties.allOf`. We independently extracted those two property constraints and evaluated their intersection with PyYAML 6.0.3 and jsonschema 4.26.0. The projected object accepts omission, 0 and 20; rejects null and 21. This projection is not full request validation, does not establish server behavior, and is not a second issue report. The SDK annotations in that revision allow `number | null`.

For a trusted, local inline JSON Schema Draft 2020-12 file and a JSON artifact:

```sh
python -m pip install jsonschema==4.26.0
python -m examples.json_schema_receipt schema.json artifact.json
```

Exit 0 means schema validation passed; 1 means a declared constraint failed; 2 means the inputs could not be reviewed. This example rejects schema references and does not allow remote resolution. It reports only the first failing keyword, not the actual value. It is capped at 1 MiB per file, rejects nonfinite decoded numbers, uses the existing strict JSON parser, and does not check optional format annotations or promise exact decimal arithmetic. It is not a sandbox for untrusted schemas, nor can it infer business semantics or prove provenance.

The real local regression uses a fictional `limit` field with intersecting nullable/nonnullable constraints: omission passes, null fails, boundary 0/20 pass, 21 fails. A genuine BatchReceipt invocation accepts the syntactically valid null artifact, while the separate schema check exits 1 and leaves the artifact unchanged. Run `python -m unittest discover -s examples -p test_json_schema_receipt.py -v`.
