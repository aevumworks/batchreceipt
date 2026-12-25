# Two conversions, one surviving file

ImageMagick 7 and Python 3.10+ are needed for this offline replay.
It uses only fictional images, creates a temporary working directory,
and removes that directory when it finishes.

From the repository root:

```sh
python examples/imagemagick_batch_replay.py
```

The fixture creates two differently colored 32×32 JPEG files named
`cover.jpg` in different input folders. The normal `magick mogrify -path
ordinary -format png red/cover.jpg blue/cover.jpg` command exits 0 with
only one `cover.png`. This is a destination naming collision, not a
claim that the conversion algorithm is defective.

The replay runs three independent checks:

* Compile a CSV contract with both inputs targeting `cover.png`. The
  compiler exits 2 without creating the contract.
* Give the synthetic source files different basenames and compile an
  explicit per-input contract for `red.png` and `blue.png`. The real
  producer and receipt both exit 0; the two delivered center pixels
  match their respective decoded JPEG center pixels.
* Try one valid source and one deliberately invalid JPEG. Both the
  producer and receipt fail, but the valid output remains in the fresh
  stage. The receipt names only `broken` as the retry candidate.

Observed with ImageMagick 7.1.1-43 (Q16, Linux): the ordinary batch has
one blue output (center pixel `srgb(0,0,254)`); the corrected batch
retains both distinct colors; the mixed producer and receipt each exit
1. Two complete replays produced identical JSON on this environment.

The independent center-pixel probe distinguishes these fictional
solid colors. It is not a complete visual-fidelity test. The general
receipt checks file delivery, not the correctness of arbitrary image
content, and it does not infer output names or rename inputs for you.
Other versions/platforms may differ; the script exits nonzero if its
declared observations no longer hold.

For the no-install standalone demo, see the [beta.2
release](https://github.com/aevumworks/batchreceipt/releases/tag/v0.1.0-beta.2).
