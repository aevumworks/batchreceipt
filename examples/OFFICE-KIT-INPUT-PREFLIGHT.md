# Name the changed input before rebuilding a published Office kit

The fixed Office kit originally had 207,735 bytes and SHA-256
`b6f927c163dba7427295a49edaa58d64eaec628539640cb886ef7d308bac6709`.
A change to the shared DOCX batch helper broke this byte contract, even though
the new native DOCX test itself passed. The fix restored that shared file
and isolated new functionality.

The new early CI step is a read-only receipt for 13 declared recipe/source
files of that fixed kit. It pins the recipe itself, seven runtime input
files (CRLF-normalized like the builder), and five exact binary/text demo
files. No recipe execution, build or automatic repin. It reports which
specified input changed or disappeared, before the expensive test suite.

```sh
python -S -B scripts/office_kit_input_receipt.py . examples/office-kit-inputs.json 4b7d34e04fe842b6d4e381dc37a134d659c55f3646d6a5607b6814ae811a488a
```

Real pinned source replay:
- [Prior source](https://github.com/aevumworks/batchreceipt/commit/a113968a7a3fd54ca293e1136b3a6b69e3e5a992): all 13 match.
- [Failed source](https://github.com/aevumworks/batchreceipt/commit/a0f5ea7b98ed69843789e2677e72eb69ac4a71a1): one changed input, `examples/docx_batch_review_core.py`.
- [Fixed source](https://github.com/aevumworks/batchreceipt/commit/d6e8b2dcef28ec775fc97f98079eba84802087d9): all 13 match again.

The actual 0/1/0 outputs are recorded in the three `office-kit-inputs-*.json`
files. Unit controls also check CRLF normalization, a changed byte and a
missing input. The prior fixed artifact pin is unchanged; exact artifact
rebuilding remains independently required. This is a specific declared
input recipe check for trusted settled local source, not a generic build
dependency scanner, supply-chain certification or proof that arbitrary
compilers/platforms produce identical output.
