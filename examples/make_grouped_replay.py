"""Compare GNU Make grouped-target freshness and per-input JSON delivery."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
MAKEFILE = """all: $(OUT)/a.json $(OUT)/b.json
$(OUT)/a.json $(OUT)/b.json &:
\t"$(PYTHON)" fixture.py "$(OUT)" "$(MODE)"
"""


def make_available():
    if os.name != "posix":
        return False
    path = shutil.which("make")
    if not path:
        return False
    version = subprocess.run([path, "--version"], capture_output=True, text=True, timeout=5)
    line = version.stdout.splitlines()[0] if version.stdout else ""
    if not line.startswith("GNU Make "):
        return False
    try:
        return tuple(map(int, line.split()[2].split(".")[:2])) >= (4, 3)
    except (ValueError, IndexError):
        return False


def run():
    if not make_available():
        raise RuntimeError("requires GNU Make 4.3 or newer")
    rows = []
    with tempfile.TemporaryDirectory(prefix="make-receipt-") as tmp:
        root = Path(tmp).resolve()
        if any(ch.isspace() for ch in str(root)):
            raise RuntimeError("this fixed Makefile needs a whitespace-free temporary path")
        (root / "Makefile").write_text(MAKEFILE, encoding="utf-8")
        shutil.copyfile(ROOT / "fixture.py", root / "fixture.py")
        contract = root / "contract.json"
        contract.write_text(json.dumps({"version": 1, "inputs": [
            {"id": name, "artifacts": [{"path": name + ".json", "kind": "json",
                                        "identity_key": "id"}]}
            for name in ("a", "b")
        ]}), encoding="utf-8")
        for mode in ("good", "partial", "swap"):
            direct = root / ("direct-" + mode)
            direct.mkdir()
            base = ["make", "-f", "Makefile", "MODE=" + mode, "PYTHON=" + sys.executable]
            result = subprocess.run([*base, "OUT=" + str(direct)], cwd=root,
                                    capture_output=True, timeout=15)
            freshness = subprocess.run([*base, "-q", "OUT=" + str(direct)], cwd=root,
                                       capture_output=True, timeout=15)
            wrapped = subprocess.run([sys.executable, str(ROOT / "batchreceipt.py"),
                                      "--contract", str(contract), "--stage",
                                      str(root / ("receipt-" + mode)), "--",
                                      *base, "OUT={out}"], cwd=root,
                                     capture_output=True, text=True, timeout=15)
            report = json.loads(wrapped.stdout)
            rows.append({"mode": mode, "make_exit": result.returncode,
                         "make_question_exit": freshness.returncode,
                         "receipt_exit": wrapped.returncode,
                         "receipt_producer_exit": report["producer_exit"],
                         "retry": report["retry_candidates"]})
    return rows


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
