# Preserve approved PDF heading/body line boundaries

32 synthetic two-line PDF pages per pypdf version (6.21.4 and 7.4.2)
vary heading size, baseline gap and text-matrix placement. Eight plain
extractions per version join the heading and body without a separator;
eight default layout extractions insert a blank line; all 32 layout
extractions with layout_mode_space_vertically=False match the authored two-line plan. The reported
version-specific regression was not reproduced: both releases exhibit
the same eight failures on these fixtures. This is not a general layout
algorithm or proof of visible rendering.

The independent receipt checks explicitly approved text lines against
a delivered UTF-8 text file, without joining whitespace or inferring
reading order. An optional final newline is accepted. It is deliberately
strict about blank lines and spaces.

```sh
python -m pip install pypdf==7.4.2
python examples/pdf_heading_native.py
python examples/pdf_heading_receipt.py approved.json delivered.txt --sha256 <approved-sha256>
```
