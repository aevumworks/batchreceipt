"""Exercise real Git checkout newline rules and standalone zipapp identity."""

import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

from scripts.build_zipapp import build

SOURCE = Path(__file__).resolve().parents[1]
PAYLOAD = ("batchreceipt.py", "LICENSE")
MODES = (
    ("false", "lf"),
    ("true", "lf"),
    ("input", "lf"),
    ("false", "crlf"),
)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def git(repo, *args):
    return subprocess.run(
        ["git", "-C", str(repo), *args], check=True, capture_output=True
    ).stdout


def run(source=SOURCE):
    """Use only a temporary repository and fictional built-in CLI demos."""
    if shutil.which("git") is None:
        raise RuntimeError("Git is required for checkout replay")
    result = []
    for policy in ("unmarked", "pinned"):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            repo = root / "fixture"
            repo.mkdir()
            git(repo, "init", "-q")
            for name in PAYLOAD:
                (repo / name).write_bytes((source / name).read_bytes())
            if policy == "pinned":
                (repo / ".gitattributes").write_bytes((source / ".gitattributes").read_bytes())
            git(repo, "-c", "core.autocrlf=false", "add", ".")
            expected = {name: sha((source / name).read_bytes()) for name in PAYLOAD}
            # Verify all stored blobs match trusted source before checkout.
            assert {name: sha(git(repo, "show", f":{name}")) for name in PAYLOAD} == expected
            for index, (autocrlf, eol) in enumerate(MODES):
                checkout = root / f"checkout-{index}"
                checkout.mkdir()
                git(
                    repo, "-c", f"core.autocrlf={autocrlf}", "-c", f"core.eol={eol}",
                    "checkout-index", f"--prefix={checkout.as_posix()}/", *PAYLOAD,
                )
                package = build(checkout)
                work = root / f"run-{index}"
                work.mkdir()
                app = work / "batchreceipt.pyz"
                app.write_bytes(package)
                command = [sys.executable, "-I", "-S", str(app)]
                version = subprocess.run(command+["--version"], cwd=work, check=True,
                                         capture_output=True, text=True).stdout.strip()
                demos = {}
                for mode in ("--demo", "--demo-recovery"):
                    proc = subprocess.run(command+[mode], cwd=work, check=True,
                                          capture_output=True, text=True)
                    demos[mode] = json.loads(proc.stdout)["demo_ok"]
                result.append({
                    "policy": policy, "autocrlf": autocrlf, "eol": eol,
                    "checkout_sha256": {n: sha((checkout / n).read_bytes()) for n in PAYLOAD},
                    "checkout_crlf": {n: (checkout / n).read_bytes().count(b"\r\n") for n in PAYLOAD},
                    "source_sha256": expected, "zipapp_sha256": sha(package),
                    "zipapp_bytes": len(package), "version": version,
                    "demo": demos, "clean_working_directory": list(work.iterdir()) == [app],
                })
    return result


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, sort_keys=True))
