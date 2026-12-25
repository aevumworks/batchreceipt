"""Run BatchReceipt production and PackReceipt delivery checks on one fictional PDF."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from reportlab.pdfgen.canvas import Canvas

BATCH = Path(__file__).resolve().parents[1] / "batchreceipt.py"
NAMES = [f"sheet-{number}.png" for number in range(1, 4)]


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def call(*args, cwd=None, expected=0):
    result = subprocess.run([str(a) for a in args], cwd=cwd, capture_output=True, text=True)
    require(result.returncode == expected, f"Unexpected exit {result.returncode}: {result.stderr}")
    return result.stdout


def producer(root, pdf, contract, name, limit):
    stage = root / name
    code = 0 if limit == 3 else 1
    receipt = json.loads(call(sys.executable, BATCH, "--contract", contract, "--stage", stage,
                              "--", "pdftoppm", "-png", "-scale-to", "400", "-f", "1", "-l",
                              limit, pdf, "{out}/sheet", expected=code))
    require(receipt["producer_exit"] == 0, "Unexpected Poppler failure")
    require(sorted(p.name for p in stage.iterdir()) == NAMES[:limit], "Unexpected producer paths")
    require(receipt["retry_candidates"] == ([] if limit == 3 else ["page-3"]),
            "Unexpected retry candidates")
    return stage, {"batch_exit": code, "producer_exit": receipt["producer_exit"],
                   "retry_candidates": receipt["retry_candidates"]}


def snapshot(pack, stage, manifest):
    call(sys.executable, "-m", "packreceipt", "scan", stage, "--out", manifest, cwd=pack)


def transfer(pack, root, stage, manifest, name, names, expected):
    archive, received = root / f"{name}.zip", root / name
    with ZipFile(archive, "w") as z:
        for filename in names:
            z.write(stage / filename, filename)
    with ZipFile(archive) as z:
        require(z.testzip() is None, "Archive CRC failed")
        z.extractall(received)
    require(sorted(p.name for p in received.iterdir()) == sorted(names), "Unexpected received paths")
    require(all(hashlib.sha256((stage / n).read_bytes()).digest() ==
                hashlib.sha256((received / n).read_bytes()).digest() for n in names),
            "Transferred bytes differ")
    report = root / f"{name}.json"
    call(sys.executable, "-m", "packreceipt", "verify", manifest, received,
         "--html", root / f"{name}.html", "--json", report, cwd=pack, expected=expected)
    result = json.loads(report.read_text(encoding="utf-8"))
    require(result["counts"]["removed"] == (1 if expected else 0), "Unexpected receipt removal count")
    return {"pack_exit": expected, "archive_crc_ok": True, "received_names": names,
            "counts": result["counts"]}


def replay(pack):
    with TemporaryDirectory() as temp:
        root = Path(temp)
        pdf = root / "fictional.pdf"
        canvas = Canvas(str(pdf), pagesize=(400, 300), invariant=1)
        for i in range(1, 4):
            canvas.drawString(40, 250, f"Synthetic drawing sheet {i}")
            canvas.rect(40, 40, 40 * i, 35 * i)
            canvas.showPage()
        canvas.save()
        contract = root / "contract.json"
        contract.write_text(json.dumps({"version": 1, "inputs": [
            {"id": f"page-{i}", "artifacts": [{"path": name, "kind": "nonempty"}]}
            for i, name in enumerate(NAMES, 1)]}), encoding="utf-8")
        partial, rejection = producer(root, pdf, contract, "partial", 2)
        full, accepted = producer(root, pdf, contract, "full", 3)
        manifest = root / "sender.json"
        snapshot(pack, full, manifest)
        good = transfer(pack, root, full, manifest, "received-full", NAMES, 0)
        bad = transfer(pack, root, full, manifest, "received-partial", NAMES[:2], 1)
        # Deliberate counterexample only: snapshot a failed production stage.
        # Correct workflow must not perform this step.
        incomplete = root / "incorrect-sender.json"
        snapshot(pack, partial, incomplete)
        self_consistent = transfer(pack, root, partial, incomplete, "received-baseline",
                                   NAMES[:2], 0)
        return {"partial_production_rejected": rejection, "complete_production": accepted,
                "complete_transfer": good, "omitted_transfer": bad,
                "unsafe_snapshot_after_failed_production_control": self_consistent}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packreceipt-root", required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps(replay(args.packreceipt_root.resolve()), indent=2))
