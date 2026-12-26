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

## Keep your original filenames: plan a distinct destination for each input

The earlier two-file control uses renamed synthetic copies. You need not
rename existing images. A mirrored folder tree still has a collision if
one folder contains both `a.jpg` and `a.jpeg`, which both map to `a.png`.
This is a separate naming case discussed in
[ImageMagick #4993](https://github.com/ImageMagick/ImageMagick/discussions/4993).

For a fresh offline example, download the exact
[beta.2 portable application](https://github.com/aevumworks/batchreceipt/releases/download/v0.1.0-beta.2/batchreceipt-0.1.0-beta.2.pyz)
as `batchreceipt.pyz` in a new empty folder. With Python 3.10+ and
ImageMagick 7 available, generate four synthetic inputs:

```sh
mkdir red blue assets
magick -size 32x32 xc:red red/cover.jpg
magick -size 32x32 xc:blue blue/cover.jpg
magick -size 32x32 xc:lime assets/a.jpg
magick -size 32x32 xc:yellow assets/a.jpeg
```

Assign stable IDs before converting, and put each intended destination in
`plan.csv`:

```csv
input_id,path,kind
001,001/cover.png,nonempty
002,002/cover.png,nonempty
003,003/a.png,nonempty
004,004/a.png,nonempty
```

Compile the plan before starting the producer:

```sh
python batchreceipt.pyz --compile-contract plan.csv --out contract.json
```

Save this small trusted producer as `convert_plan.py`. It uses explicit
source-to-destination arguments, not a basename guessed by mogrify.
The CSV is the same frozen plan used to make the contract. Use only
trusted local plans and filenames; this is not a sandbox or a general
untrusted-input converter.

```python
import csv
from pathlib import Path
import subprocess
import sys

sources = {
    "001": "red/cover.jpg",
    "002": "blue/cover.jpg",
    "003": "assets/a.jpg",
    "004": "assets/a.jpeg",
}
stage = Path(sys.argv[1])
with open("plan.csv", encoding="utf-8", newline="") as plan:
    for row in csv.DictReader(plan):
        destination = stage / row["path"]
        destination.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["magick", sources[row["input_id"]], str(destination)],
                       check=True)
```

Run with a fresh stage. Check the exit status before using the JSON
receipt.

```sh
python batchreceipt.pyz --contract contract.json --stage delivery -- python convert_plan.py '{out}' > receipt.json
```

Actual ImageMagick 7.1.1-43 and the published beta.2 zipapp (SHA-256
`562cdc809b301d18117318ab93852fb2e5dc09f52203477103790c5a297d3971`)
produced these results in a fixed input order:

| Destination policy | All four native conversion exits | Distinct PNG files | Contract preflight |
| --- | ---: | ---: | --- |
| Flatten basename | 0 | 2 | Refused (collision) |
| Mirror original subfolders | 0 | 3 | Refused (collision) |
| Explicit ID folders | 0 | 4 | Accepted |

The final row's actual receipt exits 0 and all four relative paths
match the plan. Two fresh runs gave matching center pixels using an
independent Pillow decoder: (254,0,0), (0,0,254), (0,255,1), and
(255,255,0) respectively, compared with the decoded original JPEGs.
The four original SHA-256 hashes remained unchanged in the fresh
repeat. No input renaming or copying is required for the conversion.

Swapping the two PNG contents under IDs 003 and 004 in a separate output
stage still passes the nonempty-file receipt, but fails both independent
pixel comparisons. Therefore use a content or identity check appropriate
to your real workflow if exact image attribution matters. A center pixel
is deliberately sufficient only for these synthetic solid colors, not
a general visual-fidelity metric.
