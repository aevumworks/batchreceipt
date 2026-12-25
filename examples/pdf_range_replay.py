"""Replay a reported pypdf PageRange addition problem on invented pages."""
from pathlib import Path
import json
import tempfile

from pdf_merge_receipt import compare, read_pages


def replay():
    from pypdf import PageRange, PdfReader, PdfWriter, __version__
    from reportlab.pdfgen.canvas import Canvas
    cases = [
        ("first_and_last", "0:2", "-1:", [0, 1, 9]),
        ("first_and_last_two", "0:2", "-2:", [0, 1, 8, 9]),
        ("adjacent", "0:2", "2:4", [0, 1, 2, 3]),
        ("overlapping_tail", "8:", "-3:", [7, 8, 9]),
        ("positive_gap", "0:2", "4:5", [0, 1, 4]),
    ]
    results = []
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        source = root / "source.pdf"
        canvas = Canvas(str(source), pagesize=(144, 144))
        for i in range(10):
            canvas.drawString(12, 120, f"Synthetic page {i}")
            canvas.rect(12, 12, 12 + 9 * i, 30, fill=1)
            canvas.showPage()
        canvas.save()
        reader = PdfReader(str(source))
        pages = read_pages([source])
        if len(set(pages)) != 10:
            raise AssertionError("source pages are not distinguishable")
        for name, a, b, expected in cases:
            row = {"case": name, "ranges": [a, b], "expected_indices": expected}
            pa, pb = PageRange(a), PageRange(b)
            explicit = sorted(set(range(*pa.indices(len(pages)))) |
                              set(range(*pb.indices(len(pages)))))
            if explicit != expected:
                raise AssertionError("explicit index control differs")

            def check(selection, suffix):
                candidate = root / f"{name}-{suffix}.pdf"
                w = PdfWriter()
                w.append(reader, pages=selection)
                with candidate.open("wb") as f:
                    w.write(f)
                return compare([pages[i] for i in expected], read_pages([candidate]))

            try:
                merged = pa + pb
            except ValueError:
                row["addition"] = "rejected"
            else:
                row["addition"] = str(merged)
                row["actual_indices"] = list(range(*merged.indices(len(pages))))
                row["addition_receipt"] = check(merged, "addition")
            row["explicit_receipt"] = check(explicit, "explicit")
            if not row["explicit_receipt"]["matched"]:
                raise AssertionError("explicit selection failed")
            results.append(row)
    return {"pypdf": __version__, "source_pages": 10, "cases": results}


if __name__ == "__main__":
    print(json.dumps(replay(), indent=2))
