"""Run the fixed-source delivery example in a Unicode/space path on CI."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile

from .try_delivery_chain import ROOT

SHA = "293af7b504cf9d2cec4511a91830d2fd8e667d90"
TREE = "8e33dbecc3dba2134388b966d9833567b1b0b8a9"
URL = f"https://codeload.github.com/aevumworks/packreceipt/zip/{SHA}"


def replay(archive=None):
    with tempfile.TemporaryDirectory(prefix="chain-replay-") as base:
        root = Path(base) / "交付 测试"
        root.mkdir()
        if archive is None:
            archive = root / "source.zip"
            with urllib.request.urlopen(URL, timeout=40) as response, archive.open("wb") as out:
                shutil.copyfileobj(response, out)
        with zipfile.ZipFile(archive) as z:
            z.extractall(root)
        pack = root / f"packreceipt-{SHA}"
        subprocess.run(["git", "init", "-q"], cwd=pack, check=True)
        subprocess.run(["git", "-c", "core.autocrlf=false", "-c", "core.filemode=false",
                        "add", "-f", "."], cwd=pack, check=True)
        actual_tree = subprocess.check_output(["git", "write-tree"], cwd=pack).decode("ascii").strip()
        if actual_tree != TREE:
            raise ValueError("Pinned source tree differs")
        batch = root / "batch source"
        shutil.copytree(ROOT, batch, ignore=shutil.ignore_patterns(".git", "__pycache__"))
        scratch = root / "临时 文件"
        scratch.mkdir()
        env = dict(os.environ, TMPDIR=str(scratch), TEMP=str(scratch), TMP=str(scratch))
        output = subprocess.check_output([sys.executable, "-S", "-B", "-m", "examples.try_delivery_chain",
                                          "--packreceipt-root", str(pack)], cwd=batch, env=env, timeout=180)
        expected = json.loads((ROOT / "examples/delivery-chain-observed.json").read_bytes())
        if json.loads(output) != expected or any(scratch.iterdir()):
            raise ValueError("Cross-platform replay or cleanup differs")
        return expected


if __name__ == "__main__":
    print(json.dumps(replay(Path(sys.argv[1]).resolve() if len(sys.argv) == 2 else None), sort_keys=True))
