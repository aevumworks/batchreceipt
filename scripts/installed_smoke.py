"""Run the installed console entry point from outside the source checkout."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

SOURCE = Path(__file__).resolve().parents[1]


def main():
    command = shutil.which("batchreceipt")
    if not command:
        raise RuntimeError("install the source distribution first")
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        for name in ("example.json", "fixture.py"):
            shutil.copyfile(SOURCE / name, work / name)
        result = subprocess.run(
            [command, "--contract", "example.json", "--stage", "out", "--",
             sys.executable, "fixture.py", "{out}", "partial"],
            cwd=work, capture_output=True, text=True,
        )
        receipt = json.loads(result.stdout)
        if (result.returncode != 1 or receipt["producer_exit"] != 0
                or receipt["retry_candidates"] != ["b"]
                or not (work / "out/a.json").is_file()
                or (work / "out/b.json").exists()):
            raise RuntimeError(f"unexpected installed CLI result: {result.returncode}, {receipt}")
        print("Installed CLI: partial delivery detected with producer exit 0 and correct retry ID.")


if __name__ == "__main__":
    main()
