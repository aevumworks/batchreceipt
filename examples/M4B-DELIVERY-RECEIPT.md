# One audiobook delivery contract

If you remux or archive an approved audiobook, check the decoded
audio, chapter roster and attached artwork together. A successful
command or one passing media check can conceal two other failures.

## Use it on a stable, trusted local file

With Python, FFmpeg and FFprobe installed, from the source root:

```sh
python -S -B -m examples.m4b_delivery_receipt capture approved.m4b --require-source-sha256 APPROVED_FILE_SHA256 > contract.json
python -S -B -m examples.m4b_delivery_receipt verify contract.json delivered.m4b --require-contract-sha256 CONTRACT_SHA256
```

Use your normal SHA-256 utility to calculate the independently approved
source file hash before capture and the contract hash before delivery
review. Inspect the contract before approval. Never capture from
an unapproved delivered file to manufacture a passing comparison.
A contract can also be authored independently using the three required
fields in the capture output. The checker does not alter media files.

- Audio: one stream's decoded PCM s16le hash, sample rate and channel
  count, with no resampling requested. This does not establish
  higher-bit-depth fidelity, sample-exact equivalence above 16 bits,
  speaker layout, perceptual similarity, or encoded-packet identity.
- Chapters: ordered literal titles and exact rational intervals
  using the existing [chapter receiver](M4B-CHAPTER-RECEIPT.md).
  Capture accepts only integral microsecond positions.
- Cover: exactly one attached picture and decoded non-auto-rotated
  RGBA dimensions/hash using the [cover receiver](M4B-COVER-RECEIPT.md).

Exit 0 means all three match; 1 means at least one differs, with each
verdict listed independently; 2 means the input, approval or native
observation is unavailable. The receiver is intended for strict
same-decoder delivery, not lossy transcoding or a player certification.
Stable local files only (512 MiB each), with native time and pixel
bounds for operational use, not a sandbox. No network or model API.

## Reproduce independent axes

```sh
python -S -B -m unittest examples.test_m4b_delivery_receipt
python -B -m examples.m4b_delivery_replay
```

Native FFmpeg creates eight M4B files from synthetic silence/test
tone, two literal chapter plans and two generated solid PNG covers.
Every combination of changed/preserved audio, chapter and cover is
tested. Only the approved combination passes; the other seven are
identified exactly. Wrong source or contract approval pins return 2.
All media files stay unchanged. No copyrighted audio is used.
