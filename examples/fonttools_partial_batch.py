"""Offline replay of a failed batch font export (requires fontTools)."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

import fontTools
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTCollection, TTFont

ROOT = Path(__file__).resolve().parents[1]


def make_font(path: Path, name: str) -> None:
    builder = FontBuilder(1000, isTTF=True)
    builder.setupGlyphOrder([".notdef"])
    builder.setupCharacterMap({})
    builder.setupGlyf({".notdef": TTGlyphPen(None).glyph()})
    builder.setupHorizontalMetrics({".notdef": (500, 0)})
    builder.setupHorizontalHeader(ascent=800, descent=-200)
    builder.setupNameTable(
        {"familyName": name, "styleName": "Regular", "uniqueFontIdentifier": name,
         "fullName": name, "psName": name}
    )
    builder.setupOS2()
    builder.setupPost()
    builder.save(path)


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="batchreceipt-ttx-") as work:
        root = Path(work)
        first, last = root / "first.ttf", root / "last.ttf"
        ttc = root / "collection.ttc"
        make_font(first, "BatchReceiptFirst")
        make_font(last, "BatchReceiptLast")
        coll = TTCollection()
        coll.fonts = [TTFont(first), TTFont(last)]
        try:
            coll.save(ttc)
        finally:
            coll.close()

        spec = root / "contract.json"
        ids = ("first", "collection", "last")
        spec.write_text(json.dumps({
            "version": 1,
            "inputs": [{"id": ident, "artifacts": [
                {"path": f"{ident}.ttx", "kind": "nonempty"}
            ]} for ident in ids],
        }), encoding="utf-8")
        path = root / "stage"
        cmd = [sys.executable, str(ROOT / "batchreceipt.py"), "--contract",
               str(spec), "--stage", str(path), "--",
               sys.executable, "-m", "fontTools.ttx", "-q", "-t", "name",
               "-d", "{out}", str(first), str(ttc), str(last)]
        outcome = subprocess.run(cmd, capture_output=True, text=True, check=False)
        receipt = json.loads(outcome.stdout)
        print(f"FontTools {fontTools.__version__}; BatchReceipt exit {outcome.returncode}")
        print(json.dumps(receipt, indent=2))
        first_result, middle_result, last_result = receipt["inputs"]
        if not (outcome.returncode == 1 and receipt["producer_exit"] not in (None, 0)
                and first_result["ok"] and not middle_result["ok"]
                and last_result["id"] == "last" and "collection" in receipt["retry_candidates"]):
            print(outcome.stderr, file=sys.stderr)
            return 1
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
