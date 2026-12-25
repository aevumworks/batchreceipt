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
        trial = subprocess.run([command, "--demo"], cwd=work,
                               capture_output=True, text=True, check=True)
        if not json.loads(trial.stdout)["demo_ok"] or any(work.iterdir()):
            raise RuntimeError("installed demo failed or wrote to the working directory")
        for name in ("example.json", "fixture.py"):
            shutil.copyfile(SOURCE / name, work / name)
        compiler = shutil.which("batchreceipt-contract")
        if not compiler:
            raise RuntimeError("installed contract compiler missing")
        (work / "plan.csv").write_text(
            "input_id,path,kind\na,a.json,json\nb,b.json,json\n", encoding="utf-8"
        )
        subprocess.run([compiler, "plan.csv", "--out", "compiled.json"],
                       cwd=work, capture_output=True, text=True, check=True)
        compiled = json.loads((work / "compiled.json").read_text(encoding="utf-8"))
        if [item["id"] for item in compiled["inputs"]] != ["a", "b"]:
            raise RuntimeError("compiled input IDs differ")
        for contract, stage, checked in (("example.json", "out", True),
                                         ("compiled.json", "csv-out", False)):
            result = subprocess.run(
                [command, "--contract", contract, "--stage", stage, "--",
                 sys.executable, "fixture.py", "{out}", "partial"],
                cwd=work, capture_output=True, text=True,
            )
            receipt = json.loads(result.stdout)
            if (result.returncode != 1 or receipt["producer_exit"] != 0
                    or receipt["retry_candidates"] != ["b"]
                    or not (work / stage / "a.json").is_file()
                    or (work / stage / "b.json").exists()
                    or receipt["inputs"][0]["artifacts"][0]["identity_checked"] != checked):
                raise RuntimeError(f"unexpected installed CLI result: {result.returncode}, {receipt}")
        print("Installed CLI: original and CSV-compiled contracts detect partial delivery.")



if __name__ == "__main__":
    main()
