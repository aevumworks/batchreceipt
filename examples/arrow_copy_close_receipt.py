"""Replay a local, synthetic close-time failure across PyArrow filesystems."""

import hashlib
import io
import itertools
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import pyarrow as pa
import pyarrow.fs as fs


class CommitOnClose(io.BytesIO):
    """Fixture only: buffered bytes become a file upon successful close."""

    def __init__(self, path, fail, events):
        super().__init__()
        self.path = Path(path)
        self.fail = fail
        self.events = events

    def close(self):
        if self.closed:
            return
        data = self.getvalue()
        super().close()
        self.events.append((self.path.name, len(data), self.fail))
        if self.fail:
            raise OSError("synthetic destination close failure")
        self.path.write_bytes(data)


class LocalFixtureHandler(fs.FileSystemHandler):
    def __init__(self, fail):
        self.local = fs.LocalFileSystem()
        self.fail = fail
        self.events = []

    def get_type_name(self):
        return "local-fixture"

    def open_output_stream(self, path, metadata=None):
        fail = self.fail is True or (
            self.fail == "middle" and Path(path).name == "1.txt"
        )
        return pa.PythonFile(CommitOnClose(path, fail, self.events), mode="w")

    def get_file_info(self, paths):
        return self.local.get_file_info(paths)

    def get_file_info_selector(self, selector):
        return self.local.get_file_info(selector)

    def normalize_path(self, path):
        return self.local.normalize_path(path)

    def create_dir(self, path, recursive):
        return self.local.create_dir(path, recursive=recursive)

    def delete_dir(self, path):
        return self.local.delete_dir(path)

    def delete_dir_contents(self, path, missing_dir_ok):
        return self.local.delete_dir_contents(path, missing_dir_ok=missing_dir_ok)

    def delete_root_dir_contents(self):
        raise NotImplementedError()

    def delete_file(self, path):
        return self.local.delete_file(path)

    def move(self, src, dest):
        return self.local.move(src, dest)

    def copy_file(self, src, dest):
        return self.local.copy_file(src, dest)

    def open_input_file(self, path):
        return self.local.open_input_file(path)

    def open_input_stream(self, path):
        return self.local.open_input_stream(path)

    def open_append_stream(self, path, metadata=None):
        raise NotImplementedError()


def run_case(shape, fail, threads, stale):
    with TemporaryDirectory() as directory:
        root = Path(directory)
        source, dest = root / "src", root / "dest"
        source.mkdir()
        dest.mkdir()
        for i in range(3 if shape == "directory" else 1):
            (source / f"{i}.txt").write_bytes(bytes([65 + i]) * 11)
            if stale:
                (dest / f"{i}.txt").write_bytes(b"?" * 11)
        # Freeze expected bytes before the producer is called.
        expected = {f.name: f.read_bytes().hex() for f in source.iterdir()}
        contract = {
            "version": 1,
            "inputs": [
                {
                    "id": name,
                    "artifacts": [{
                        "path": name,
                        "kind": "file",
                        "expected_sha256": hashlib.sha256(bytes.fromhex(data)).hexdigest(),
                    }],
                }
                for name, data in sorted(expected.items())
            ],
        }
        plan = root / "plan.json"
        plan.write_text(json.dumps(contract, sort_keys=True), encoding="utf-8")
        pin = hashlib.sha256(plan.read_bytes()).hexdigest()
        handler = LocalFixtureHandler(fail)
        target = fs.PyFileSystem(handler)
        src = str(source if shape == "directory" else source / "0.txt")
        dst = str(dest if shape == "directory" else dest / "0.txt")
        error = None
        try:
            fs.copy_files(
                src, dst,
                source_filesystem=fs.LocalFileSystem(), destination_filesystem=target,
                use_threads=threads, chunk_size=4,
            )
        except Exception as exc:
            # Record the actual result even if a newer Arrow version fixes the issue.
            error = type(exc).__name__
        actual = {f.name: f.read_bytes().hex() for f in dest.iterdir()}
        command = [
            sys.executable, "-I", "-S",
            str(Path(__file__).resolve().parents[1] / "batchreceipt.py"),
            "--verify-stage", "--contract", str(plan), "--stage", str(dest),
            "--require-contract-sha256", pin,
        ]
        result = subprocess.run(command, capture_output=True, text=True, check=False)
        receipt = json.loads(result.stdout)
        return dict(
            shape=shape, fail=fail, threads=threads, stale=stale, error=error,
            events=sorted(handler.events), expected=expected, actual=actual,
            receipt_exit=result.returncode, retry_candidates=receipt["retry_candidates"],
        )


def run():
    cases = []
    for shape in ("file", "directory"):
        modes = (False, True, "middle") if shape == "directory" else (False, True)
        for fail, threads, stale in itertools.product(modes, (False, True), (False, True)):
            cases.append(run_case(shape, fail, threads, stale))
    return dict(pyarrow=pa.__version__, cases=cases)


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, sort_keys=True))
