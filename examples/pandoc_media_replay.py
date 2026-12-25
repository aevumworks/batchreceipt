"""Synthetic DOCX -> HTML delivery replay with actual Pandoc (no network)."""
import base64
from collections import Counter
from html.parser import HTMLParser
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]


class Images(HTMLParser):
    def __init__(self):
        super().__init__()
        self.sources = []

    def handle_starttag(self, tag, attrs):
        if tag == "img":
            self.sources.append(dict(attrs).get("src"))


def replay():
    from docx import Document
    from PIL import Image

    pandoc = shutil.which("pandoc")
    if not pandoc:
        raise RuntimeError("Pandoc is required")
    # This fixture uses a trusted producer and explicitly chosen output folder.
    producer = """
import subprocess, sys
pandoc, source, stage, mode = sys.argv[1:]
flags = {"plain": [], "extract": ["--extract-media=."],
         "embed": ["--standalone", "--embed-resources", "--metadata", "title=Fixture"]}[mode]
raise SystemExit(subprocess.run([pandoc, source, "-t", "html", "-o", "report.html", *flags],
                                cwd=stage, check=False).returncode)
"""
    with TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        doc = Document()
        originals = []
        for i, color in enumerate(("red", "blue"), 1):
            path = root / f"source-{i}.png"
            Image.new("RGB", (32, 32), color).save(path)
            originals.append(path.read_bytes())
            doc.add_picture(str(path))
        source = root / "report.docx"
        doc.save(source)
        # Pin the fixture's expected two distinct image files from its source
        # packaging, independently compare against the original PNGs.
        names = ["media/image1.png", "media/image2.png"]
        with ZipFile(source) as archive:
            expected = [archive.read("word/" + name) for name in names]
        assert expected == originals
        rows = []
        for mode in ("plain", "extract", "embed"):
            stage = root / mode
            artifacts = [{"path": "report.html", "kind": "nonempty"}]
            if mode != "embed":
                artifacts += [{"path": name, "kind": "nonempty"} for name in names]
            contract = root / f"{mode}.json"
            contract.write_text(json.dumps({"version": 1, "inputs": [
                {"id": "report", "artifacts": artifacts}]}), encoding="utf-8")
            p = subprocess.run([sys.executable, str(ROOT / "batchreceipt.py"),
                                "--contract", str(contract), "--stage", str(stage),
                                "--", sys.executable, "-c", producer, pandoc, str(source),
                                "{out}", mode], capture_output=True, text=True)
            report = json.loads(p.stdout)
            parser = Images()
            parser.feed((stage / "report.html").read_text(encoding="utf-8"))
            actual = []
            for src in parser.sources:
                if mode == "embed":
                    prefix = "data:image/png;base64,"
                    assert src.startswith(prefix)
                    actual.append(base64.b64decode(src[len(prefix):], validate=True))
                else:
                    # Only the exact two generated, expected relative paths.
                    known = src.removeprefix("./")
                    assert known in names
                    image = stage / known
                    if image.is_file():
                        actual.append(image.read_bytes())
            rows.append(dict(mode=mode, producer_exit=report["producer_exit"],
                             receipt_exit=p.returncode, html_images=len(parser.sources),
                             readable_images=len(actual), ordered_source_match=actual == expected,
                             source_multiset_match=Counter(actual) == Counter(expected),
                             retry_candidates=report["retry_candidates"]))
        assert [(x["producer_exit"], x["receipt_exit"], x["readable_images"],
                 x["ordered_source_match"], x["retry_candidates"]) for x in rows] == [
                     (0, 1, 0, False, ["report"]), (0, 0, 2, True, []), (0, 0, 2, True, [])]
        return dict(pandoc=subprocess.check_output([pandoc, "--version"], text=True).splitlines()[0],
                    rows=rows)


if __name__ == "__main__":
    print(json.dumps(replay(), indent=2))
