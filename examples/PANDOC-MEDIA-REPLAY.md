# A successful DOCX-to-HTML conversion can omit both images

An HTML fragment can contain image references without having delivered
the actual assets. The correct output contract differs depending on
whether the intended result is a folder with separate files or one HTML
file with embedded media.

```sh
python -m pip install python-docx Pillow
python examples/pandoc_media_replay.py
python -m unittest discover -s examples -p test_pandoc_media_replay.py -v
```

Install Pandoc separately from its official project. Actual replay on
Pandoc 3.1.11.1, python-docx 1.2.0 and Pillow 13.0.0: two original,
distinct 32×32 PNG images are inserted into an invented DOCX. The
independent expectation is confirmed against its package's two media
members and original pixel-file bytes. No user document or network
resource is needed. A tiny fixed wrapper runs Pandoc in the newly
created stage so extracted relative links remain relative.

| Mode | Pandoc exit | HTML image elements | Available image payloads | BatchReceipt exit |
| --- | ---: | ---: | ---: | ---: |
| Plain HTML fragment | 0 | 2 | 0 | 1 |
| `--extract-media=.` | 0 | 2 | 2 | 0 |
| `--standalone --embed-resources` | 0 | 2 | 2 | 0 |

The plain conversion produces only `report.html` and references
`media/image1.png` and `media/image2.png`. The extracted version delivers
both files; the embedded version includes both via PNG data URLs and
requires only the HTML file in its structural contract. The independent
fixture check compares the local or decoded embedded PNG bytes in order
with the original two assets. Both corrected scenarios match exactly.

This is expected behavior of the chosen Pandoc options; see the
[media extraction](https://pandoc.org/MANUAL.html#option--extract-media)
and [embedded resources](https://pandoc.org/MANUAL.html#option--embed-resources)
documentation. It is not a Pandoc defect or proof that any arbitrary
DOCX is rendered correctly. BatchReceipt itself checks the declared
nonempty files, not the HTML references or image identities. The extra
check only inspects the deliberately generated fixture; it is not a
generic HTML validator. For a real delivery, establish which resources
are required independently of the export, and keep the source and
any private output local.
