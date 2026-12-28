"""Read-only batch delivery verification for a pinned GitHub composite action."""
import json
import os
from pathlib import Path, PurePosixPath, PureWindowsPath
import re
import stat
import subprocess
import sys

PROGRAM = Path(__file__).resolve().parents[1] / "batchreceipt.py"


def workspace_path(root, value):
    path = PurePosixPath(value)
    if (not value or len(value) > 4096 or "\\" in value or ":" in value
            or any(ord(c) < 32 for c in value) or path.is_absolute()
            or path.as_posix() != value or not path.parts
            or any(p in (".", "..") or p.casefold() == ".git"
                   or p.endswith((" ", ".")) or PureWindowsPath(p).is_reserved()
                   for p in path.parts)):
        raise ValueError("ordinary workspace-relative path required")
    current = root
    for part in path.parts:
        current /= part
        try:
            info = current.lstat()
        except FileNotFoundError:
            continue
        if stat.S_ISLNK(info.st_mode) or (getattr(info, "st_file_attributes", 0)
                & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)):
            raise ValueError("linked action path")
    if not current.resolve().is_relative_to(root):
        raise ValueError("path escapes workspace")
    return current


def verify(env):
    root = Path(env["GITHUB_WORKSPACE"]).resolve(strict=True)
    if not root.is_dir():
        raise ValueError("workspace unavailable")
    contract, stage, report = [workspace_path(root, env[key]) for key in
                               ("BATCH_CONTRACT", "BATCH_STAGE", "BATCH_REPORT")]
    pin = env["BATCH_CONTRACT_PIN"]
    if not re.fullmatch("[0-9a-f]{64}", pin):
        raise ValueError("independent contract SHA256 required")
    if not contract.is_file() or not stage.is_dir():
        raise ValueError("contract or stage unavailable")
    if (contract.resolve().is_relative_to(stage.resolve())
            or report.resolve().is_relative_to(stage.resolve())
            or report.exists() or not report.parent.is_dir()):
        raise ValueError("contract and new report must be outside the stage")
    result = subprocess.run(
        [sys.executable, "-I", "-S", "-B", str(PROGRAM), "--verify-stage",
         "--contract", str(contract), "--stage", str(stage),
         "--require-contract-sha256", pin, "--require-distinct-files"],
        capture_output=True, check=False, timeout=240,
    )
    if result.returncode not in (0, 1, 2):
        raise ValueError("verification process unavailable")
    data = json.loads(result.stdout)
    if (not isinstance(data, dict) or data.get("phase") != "stage_verification"
            or data.get("producer_executed") is not False
            or data.get("artifacts_match") is not (result.returncode == 0)
            or (result.returncode != 2 and data.get("contract_sha256") != pin)):
        raise ValueError("invalid verification evidence")
    # Never overwrite evidence or put a report into the candidate delivery.
    with report.open("xb") as target:
        target.write(result.stdout)
    return result.returncode


def run(env):
    try:
        code = verify(env)
    except (OSError, ValueError, KeyError, subprocess.TimeoutExpired, RecursionError):
        print("BatchReceipt action: invalid inputs or unavailable evidence", file=sys.stderr)
        code = 2
    try:
        with Path(env["GITHUB_OUTPUT"]).open("a", encoding="utf8") as target:
            target.write(f"exit-code={code}\nverdict={ {0:'matched',1:'differs',2:'unavailable'}[code]}\n")
    except (OSError, KeyError):
        print("BatchReceipt action: runner output unavailable", file=sys.stderr)
        return 2
    return code


if __name__ == "__main__":
    raise SystemExit(run(os.environ))
