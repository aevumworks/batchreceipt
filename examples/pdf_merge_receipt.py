"""Compare an ordered PDF merge with the rendered sequence of approved inputs."""
import argparse
import hashlib
import json
import math
from pathlib import Path

MAX_PAGES = 200
MAX_PAGE_PIXELS = 10_000_000


def read_pages(paths, *, include_labels=False):
    # PDFium and Pillow are optional; the core BatchReceipt still has no
    # external dependencies. Only render caller-selected local documents.
    import pypdfium2 as pdfium
    result = []
    for path in paths:
        with pdfium.PdfDocument(path) as document:
            if not 1 <= len(document) <= MAX_PAGES-len(result):
                raise ValueError("document is empty or page budget exceeded")
            for index, page in enumerate(document):
                try:
                    w,h = page.get_size()
                    if (not all(math.isfinite(n) and n > 0 for n in (w,h))
                            or math.ceil(w)*math.ceil(h)>MAX_PAGE_PIXELS):
                        raise ValueError("invalid page geometry or pixel budget exceeded")
                    bitmap=page.render(scale=1)
                    try:
                        image=bitmap.to_pil().convert("RGB")
                        entry = (image.size, hashlib.sha256(image.tobytes()).digest())
                        if include_labels:
                            entry += (document.get_page_label(index),)
                        result.append(entry)
                    finally:
                        bitmap.close()
                finally:
                    page.close()
    return result


def compare(expected, actual):
    if not expected or not actual:
        raise ValueError("nonempty expected and actual page sequences required")
    changes = [i for i,(a,b) in enumerate(zip(expected,actual),1) if a != b]
    missing = list(range(len(actual)+1,len(expected)+1))
    extra = list(range(len(expected)+1,len(actual)+1))
    return {"expected_pages":len(expected),"actual_pages":len(actual),
            "different_rendered_positions":changes,"missing_tail_positions":missing,
            "extra_tail_positions":extra,"matched":not (changes or missing or extra)}


def compare_with_labels(expected, actual):
    result = compare([entry[:2] for entry in expected], [entry[:2] for entry in actual])
    changes = [i for i, (a, b) in enumerate(zip(expected, actual), 1) if a[2] != b[2]]
    result["different_page_label_positions"] = changes
    result["matched"] = result["matched"] and not changes
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("candidate",type=Path)
    p.add_argument("reference",type=Path,nargs="+",help="independently approved input PDFs in expected order")
    p.add_argument("--require-page-labels", action="store_true",
                   help="also compare PDFium-reported page labels (not printed page numbers)")
    args=p.parse_args()
    try:
        import pypdfium2 as pdfium
        expected = read_pages(args.reference, include_labels=args.require_page_labels)
        actual = read_pages([args.candidate], include_labels=args.require_page_labels)
        result = (compare_with_labels if args.require_page_labels else compare)(expected, actual)
    except ImportError:
        p.error("optional PDFium/Pillow dependencies unavailable")
    except (OSError,ValueError,pdfium.PdfiumError) as e:
        p.error(str(e))
    print(json.dumps(result,indent=2))
    return int(not result["matched"])


if __name__ == "__main__":
    raise SystemExit(main())
