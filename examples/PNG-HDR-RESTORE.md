# Restore approved HDR light-level declarations without recompressing

The [native PNG HDR receipt](PNG-HDR-RECEIPT.md) reveals eight actual
OpenImageIO round trips where pixel samples and cICP survived but
cLLI disappeared. This recovery tool copies the exact approved
complete cLLI chunk, including its CRC and original integer fields.

It is deliberately narrow: a bounded RGB16 PNG with the explicit
BT.2020/PQ full-range RGB cICP tuple [9,16,0,1] must have identical
decoded dimensions and pixel sample hash in both source and delivered
file. The selected cHRM/gAMA/iCCP/sRGB/mDCV/sBIT declarations must
also agree byte for byte. Both entire files must be independently
pinned for the CLI. Absent approved cLLI, changed pixels/color,
duplicate metadata, or conflicting existing cLLI is refused.
An already matching cLLI returns the original received bytes.

No new MaxCLL or MaxFALL is measured or inferred. Zero fields remain
unknown; the caller must establish that this approved metadata is
appropriate for the unchanged content. It inserts the original
chunk before IDAT, never re-encodes pixels, verifies the candidate
against the approved source, exclusively creates a separate output
and verifies its written bytes. Removing that inserted chunk
reconstructs every byte of the received file. No claim of general
HDR color management or tone mapping.

```sh
python -S -B -m examples.png_hdr_restore examples/png-hdr-demo/source.png examples/png-hdr-demo/oiio-copy.png recovered.png --source-sha256 7f40849130c1ee9feaf3fa737caf4ef11db75f4a180fe744bc5bb999950bbdb3 --received-sha256 f8aa3db6c7eae0951987f85c3dd4c9aba402307f49b5e792245d81d0c361caec
python -S -B examples/png_hdr_receipt.py examples/png-hdr-demo/source.png recovered.png --source-sha256 7f40849130c1ee9feaf3fa737caf4ef11db75f4a180fe744bc5bb999950bbdb3
```

Actual source and received fixtures remain unchanged. Exit 0 verified
new output, exit 2 refused or unavailable. A second run with the same
output name does not overwrite it.

The actual OpenImageIO 3.2.3.0 round-trip controls restored all eight
missing cLLI records, including unknown and fractional stored values;
two absent-source controls refused. All other delivered bytes were
identical. Six dependency-free receipt/recovery tests, plus pinned
native replay.
