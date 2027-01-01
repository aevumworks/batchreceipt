# Published beta.2 or current development source?

Start with the [published portable beta.2](https://github.com/aevumworks/batchreceipt/releases/tag/v0.1.0-beta.2)
for the demo, three-column CSV plan compiler, declared file checks and
optional strict directory naming/direct producer timeout. Its release
assets are unchanged. The development source adds stricter optional
acceptance modes; do not assume these work in the old binary.

[Portable build reproducibility across Git checkout settings](PORTABLE-CHECKOUT-REPRODUCIBILITY.md): eight actual standalone builds and 16 successful demos now include canonical checkout bytes.

## Actual portable CLI compatibility replay

We downloaded the fixed release artifact independently and verified its
SHA-256 `562cdc809b301d18117318ab93852fb2e5dc09f52203477103790c5a297d3971`.
A fresh checkout at [7381c53](https://github.com/aevumworks/batchreceipt/tree/7381c5303cd11bb5c9183e1a758b10ba8d92ea0b)
built a separate development zipapp (32,980 bytes, version `0.1.0b3.dev0`).
Both were executed by CPython 3.12.16 with `-I` from outside the checkout,
no installation or external services. Actual process exit codes:

| Operation | Beta.2 | Development |
| --- | ---: | ---: |
| `--version` | 2 (not supported) | 0 |
| `--demo` | 0 | 0 |
| Three-column CSV compiler | 0 | 0 |
| Four-column digest CSV compiler | 2 | 0 |
| `--validate-contract` | 2 | 0 |
| Ordinary acceptance, declared file + extra | 0 | 0 |
| Incorrect known artifact digest | 2 (field unsupported) | 1 |
| `--exact-stage`, extra present | 2 | 1 |
| Matching `--require-contract-sha256` | 2 | 0 |
| Wrong `--require-contract-sha256` | 2 (option unsupported) | 2 (pin rejected) |
| `--verify-stage` with extra file | 2 | 1 |


The development compiler now also accepts optional identity, row-count and
JSON-array header columns, checked in `test_extended_contract_csv.py`;
these are source-only capabilities, not a new beta.2 release. The newer
source also supports `--select-retry-contract` for pinned exact-stage
receipts; it only writes a selected contract and never reruns a producer. A
separate `--verify-recovery` checks whole groups across disjoint stages
without copying or launching anything. The source-only `--demo-recovery`
command exercises both operations on fixed fictional producers and verifies
whole-group recovery without mixing stages.

Exit 2 is not a failed delivery receipt; it signals invocation or
preflight failure. The released binary rejected unsupported digest
contracts rather than silently ignoring them; the stage was not created.
In development, the deliberately wrong artifact digest and extra file
were actually evaluated after production and returned 1. Both rejected
the wrong pin before stage creation for the different reasons above.
For a fixed beta.2 artifact, identify it by the published SHA-256, not
`--version`. These are snapshot-specific observations, not a new release.

## Reproduce with separately trusted local binaries

From the source checkout (use new output paths):

```sh
python scripts/build_zipapp.py --out batchreceipt-source.pyz
python examples/preview_capability_replay.py batchreceipt-0.1.0-beta.2.pyz batchreceipt-source.pyz
```

The example verifies the beta.2 file against the published digest before
executing it. Build the dev zipapp from a trusted checkout; the script
runs both files, and is not a sandbox or artifact signature verifier. It
creates fictional plans and stage directories in temporary space only.
The development-only integration test builds and exercises a fresh local
zipapp, without downloading the old artifact:

```sh
python -m unittest discover -s examples -p test_preview_capability_replay.py -v
```
