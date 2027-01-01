# Check for collapsed black thumbnails

[Immich #34602](https://github.com/immich-app/immich/issues/34602) reports black TIFF previews. We tested invented nonprivate scans using Pillow 13.0.0 and Sharp 0.35.6 (libvips 8.18.8), not an Immich server. Four uncompressed TIFF GPS cases (absent, empty, complete, version only) and two compressed no-GPS controls all retained identical decoded RGB and generated nonblack PNG thumbnails. **This did not reproduce the reported failure**. All six deliberately black replacement thumbnails were flagged.

For an existing local archive source and thumbnail:

```sh
python -m pip install Pillow==13.0.0
python -B -m examples.preview_signal_receipt scan.tif thumbnail.png --require-source-sha256 <approved-sha256>
```

Exit 1 flags a uniformly near-black thumbnail (all RGB channels at most 2) when at least a quarter of the approved source pixels have a channel above 32. Exit 0 means only this specific collapse policy was not triggered; 2 is unavailable or dark source not assessed. The policy assumes a full-image non-cropping preview, not intentional edits, color changes, or alpha compositing. It is not an image similarity score, does not prove the correct photo or colors, and does not modify files. Single opaque L/RGB/RGBA images only; 16 million pixels and 64 MiB per file. Use a separately approved source digest.

Native replay: install Sharp 0.35.6 into a local Node project and make it available to Node (NODE_PATH), then `python -B -m examples.preview_signal_native`. No GPS coordinates come from real photos. Compressed nested-GPS generation is excluded: Pillow's libtiff writer did not accept the nested dictionary in that path.

## Bounded memory on large images

Grayscale now uses its native histogram. Color processing merges max-channel histograms from tiles at most 4096 × 128 pixels, including an opacity check for each RGBA tile. The full decoded source may still be held by Pillow; this limits additional color copies, not all decoder memory. L/RGB images with declared color-key transparency are also rejected rather than treating hidden pixels as opaque.

The [recorded local Linux benchmark](preview-signal-benchmark.json) used five alternating baseline/candidate pairs per mode in fresh processes, each on an invented 4000 × 4000 PNG. All 30 result summaries matched exactly.

| Mode | Whole image peak RSS (KiB) | Bounded peak RSS (KiB) | Reduction |
|---|---:|---:|---:|
| L | 172,892 | 32,224 | 81% |
| RGB | 219,744 | 85,984 | 61% |
| RGBA | 219,824 | 85,992 | 61% |

These are median whole-process peaks, including image decode and Python, not extra-allocation estimates or real Immich performance. Local timing varied with concurrent work. Run independently with `python -B -m examples.preview_signal_benchmark` on Linux. The focused tests check 114 seeded mode/size combinations, tile edges, and single nonopaque pixels, and the original six native preview acceptance decisions remain unchanged.
