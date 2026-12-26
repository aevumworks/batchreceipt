import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import unicodedata

from batchreceipt import load_contract, portable_name_key

HERE = Path(__file__).resolve().parent
PROGRAM = HERE / "batchreceipt.py"
PRODUCER = HERE / "fixture.py"


def inputs(kind="json"):
    return [{"id": x, "artifacts": [
        {"path": x + ".json", "kind": kind, **({"identity_key": "id"} if kind == "json" else {})}
    ]} for x in ("a", "b")]


class BatchTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="batchreceipt ")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.stage = self.root / "本轮 output"
        self.contract = self.root / "contract.json"

    def call(self, mode="good", spec=None, command=None, present=True, strict=False):
        self.contract.write_text(json.dumps(
            {"version": 1, "inputs": inputs() if spec is None else spec}
        ), encoding="utf-8")
        args = [sys.executable, str(PROGRAM), "--contract", str(self.contract),
                "--stage", str(self.stage)]
        if strict:
            args.append("--strict-directory-names")
        args.append("--")
        if command is None:
            command = [sys.executable, str(PRODUCER)]
            if present:
                command += ["{out}", mode]
        p = subprocess.run(args + command, capture_output=True, text=True, check=False)
        return p.returncode, json.loads(p.stdout)

    def test_gold(self):
        code, r = self.call()
        self.assertEqual(code, 0)
        self.assertTrue(r["ok"])
        self.assertTrue(r["inputs"][1]["artifacts"][0]["identity_checked"])

    def test_missing(self):
        code, r = self.call("none")
        self.assertEqual((code, r["producer_exit"], r["retry_candidates"]), (1, 0, ["a", "b"]))

    def test_partial(self):
        code, r = self.call("partial")
        self.assertEqual((code, r["retry_candidates"]), (1, ["b"]))

    def test_truncated(self):
        code, r = self.call("invalid")
        self.assertEqual((code, r["inputs"][1]["artifacts"][0]["status"]), (1, "invalid_json"))

    def test_duplicate_keys(self):
        code, r = self.call("duplicate-key")
        self.assertEqual((code, r["inputs"][1]["artifacts"][0]["status"]), (1, "invalid_json"))

    def test_swapped(self):
        code, r = self.call("swap")
        self.assertEqual((code, r["retry_candidates"]), (1, ["a", "b"]))
        self.assertEqual(r["inputs"][1]["artifacts"][0]["status"], "wrong_identity")

    def test_writer_failed_despite_artifacts(self):
        code, r = self.call("failed")
        self.assertEqual((code, r["producer_exit"], r["retry_candidates"]), (1, 7, []))

    def test_preexisting_directory_is_refused_even_if_outputs_exist(self):
        self.stage.mkdir()
        (self.stage / "a.json").write_text('{"id":"a"}', encoding="utf-8")
        (self.stage / "b.json").write_text('{"id":"b"}', encoding="utf-8")
        code, r = self.call()
        self.assertEqual(code, 2)
        self.assertIn("preflight_error", r)
        self.assertEqual((self.stage / "a.json").read_text(encoding="utf-8"), '{"id":"a"}')

    def test_collision_detected_before_spawn(self):
        spec = inputs()
        spec[1]["artifacts"][0]["path"] = "A.JSON"
        self.assertEqual(self.call(spec=spec)[0], 2)
        self.assertFalse(self.stage.exists())

    def test_path_conflict(self):
        spec = inputs()
        spec[1]["artifacts"][0]["path"] = "a.json/b.json"
        self.assertEqual(self.call(spec=spec)[0], 2)

    def test_canonical_name_collision_detected_before_spawn(self):
        for index, names in enumerate((("Café.txt", "Cafe\u0301.txt"),
                      ("가.txt", "\u1100\u1161.txt"),
                      ("Café", "Cafe\u0301/out.txt"),
                      ("Café.txt", "CAFE\u0301.txt"))):
            with self.subTest(names=names):
                self.stage = self.root / f"stage {index}"
                spec = [{"id": str(i), "artifacts": [{"path": name}]}
                        for i, name in enumerate(names)]
                code, result = self.call(spec=spec)
                self.assertEqual(code, 2)
                self.assertIn("collision", result["preflight_error"])
                self.assertFalse(self.stage.exists())

    def test_strict_directory_alias_refuses_before_spawn(self):
        for index, names in enumerate((
            ("Art/cover.txt", "art/logo.txt"),
            ("Café/a.txt", "Cafe\u0301/b.txt"),
            ("shared/A/a.txt", "shared/a/b.txt"),
        )):
            with self.subTest(names=names):
                self.stage = self.root / f"strict {index}"
                spec = [{"id": str(i), "artifacts": [{"path": name}]}
                        for i, name in enumerate(names)]
                self.contract.write_text(json.dumps({"version": 1, "inputs": spec}), encoding="utf-8")
                # The default contract behavior remains unchanged.
                self.assertEqual(load_contract(self.contract), spec)
                code, receipt = self.call(spec=spec, strict=True)
                self.assertEqual(code, 2)
                self.assertIn("directory name collision", receipt["preflight_error"])
                self.assertFalse(self.stage.exists())

    def test_strict_shared_spelling_allowed(self):
        spec = [{"id": "a", "artifacts": [{"path": "Art/cover.txt"}]},
                {"id": "b", "artifacts": [{"path": "Art/logo.txt"}]}]
        program = ("from pathlib import Path; import sys; p=Path(sys.argv[1])/'Art'; "
                   "p.mkdir(); (p/'cover.txt').write_text('cover'); (p/'logo.txt').write_text('logo')")
        code, receipt = self.call(spec=spec, strict=True,
                                  command=[sys.executable, "-c", program, "{out}"])
        self.assertEqual(code, 0)
        self.assertTrue(receipt["ok"])
        self.assertEqual(sorted(x.name for x in (self.stage/"Art").iterdir()), ["cover.txt","logo.txt"])

    def test_canonical_decomposition_pairs_have_equal_keys(self):
        # This checks the Unicode policy, not a particular filesystem.
        for codepoint in range(0x110000):
            if 0xD800 <= codepoint <= 0xDFFF:
                continue
            char = chr(codepoint)
            decomposed = unicodedata.normalize("NFD", char)
            if decomposed != char:
                self.assertEqual(portable_name_key(char), portable_name_key(decomposed))

    def test_distinct_portable_names_preserve_spelling(self):
        for names in (("Cafe.txt", "Café.txt"), ("甲.txt", "乙.txt"),
                      ("Café/a.txt", "Cafe\u0301/b.txt"),
                      ("a.txt", "Ａ.txt")):
            with self.subTest(names=names):
                spec = [{"id": str(i), "artifacts": [{"path": name}]}
                        for i, name in enumerate(names)]
                self.contract.write_text(json.dumps({"version": 1, "inputs": spec}),
                                         encoding="utf-8")
                self.assertEqual(load_contract(self.contract), spec)

    def test_portable_paths(self):
        for path in ("../outside", "C:out", "//server/dir", "report/COM1.txt", "out."):
            with self.subTest(path=path):
                spec = inputs()
                spec[0]["artifacts"][0]["path"] = path
                self.assertEqual(self.call(spec=spec)[0], 2)

    def test_device_name_space_before_extension_is_not_portable(self):
        # The portable policy is conservative even on POSIX. DOS device
        # stem checks ignore ASCII spaces before the extension.
        names = ("nul .txt", "CON  .csv", "folder/COM¹ .log",
                 "folder/LPT9 .csv", "CONIN$ .txt", "AUX .x/normal.txt")
        for index, name in enumerate(names):
            with self.subTest(name=name):
                self.stage = self.root / f"device-{index}"
                marker = self.root / f"marker-{index}"
                spec = [{"id": "a", "artifacts": [{"path": name}]}]
                code, receipt = self.call(spec=spec, command=[
                    sys.executable, "-c",
                    "from pathlib import Path; import sys; Path(sys.argv[1]).touch()",
                    str(marker), "{out}"])
                self.assertEqual(code, 2)
                self.assertIn("preflight_error", receipt)
                self.assertFalse(self.stage.exists())
                self.assertFalse(marker.exists())

    def test_device_stem_matching_preserves_ordinary_spaces(self):
        names = ("report nul .txt", "NULish .txt", "NUL\u00a0.txt",
                 "COM10 .log", "report .txt", "合法 空格.txt")
        spec = [{"id": str(i), "artifacts": [{"path": name}]}
                for i, name in enumerate(names)]
        self.contract.write_text(json.dumps({"version": 1, "inputs": spec}),
                                 encoding="utf-8")
        self.assertEqual(load_contract(self.contract), spec)

    def test_unpaired_surrogates_rejected_before_producer(self):
        # Python's JSON parser can decode escaped unpaired surrogates.
        # They cannot represent portable Unicode filenames, even on POSIX
        # where surrogateescape can map some of them to file-name bytes.
        for index, name in enumerate(("\ud800.txt", "bad\udcff.txt",
                                      "dir\udfff/file.txt")):
            with self.subTest(name=ascii(name)):
                self.stage = self.root / f"surrogate-{index}"
                marker = self.root / f"producer-{index}"
                spec = [{"id": "a", "artifacts": [{"path": name}]}]
                code, receipt = self.call(spec=spec, command=[
                    sys.executable, "-c",
                    "from pathlib import Path; import sys; Path(sys.argv[1]).touch()",
                    str(marker), "{out}"])
                self.assertEqual(code, 2)
                self.assertIn("preflight_error", receipt)
                self.assertFalse(self.stage.exists())
                self.assertFalse(marker.exists())

    def test_supplementary_unicode_filename_still_delivered(self):
        # JSON's valid surrogate pair decodes to one Unicode scalar. The
        # actual producer can create it without loss or normalization.
        name = "中文 \U0001f600.txt"
        spec = [{"id": "a", "artifacts": [{"path": name, "kind": "nonempty"}]}]
        program = ("from pathlib import Path; import sys; "
                   "(Path(sys.argv[1]) / '\\u4e2d\\u6587 \\U0001f600.txt').write_text('ok')")
        code, receipt = self.call(spec=spec, command=[
            sys.executable, "-c", program, "{out}"])
        self.assertEqual(code, 0)
        self.assertEqual(receipt["inputs"][0]["artifacts"][0]["path"], name)
        self.assertEqual((self.stage / name).read_text(), "ok")

    def test_explicitly_allowed_empty(self):
        code, r = self.call("empty", spec=inputs("file")[:1])
        self.assertEqual((code, r["inputs"][0]["artifacts"][0]["bytes"]), (0, 0))

    def test_empty_rejected_if_required(self):
        code, r = self.call("empty", spec=inputs("nonempty")[:1])
        self.assertEqual((code, r["inputs"][0]["artifacts"][0]["status"]), (1, "empty"))

    def test_artifact_must_be_file(self):
        code, r = self.call("directory", spec=inputs("file")[:1])
        self.assertEqual((code, r["inputs"][0]["artifacts"][0]["status"]), (1, "not_regular_file"))

    def test_requires_explicit_stage_argument(self):
        self.assertEqual(self.call(present=False)[0], 2)
        self.assertFalse(self.stage.exists())

    @unittest.skipUnless(shutil.which("ffmpeg"), "FFmpeg not installed")
    def test_real_ffmpeg_strict_cannot_see_undeclared_to_tool_output(self):
        spec = [{"id": x, "artifacts": [{"path": x + ".wav", "kind": "nonempty"}]}
                for x in ("present", "missing")]
        command = ["ffmpeg", "-v", "error", "-xerror", "-abort_on", "empty_output",
                   "-f", "lavfi", "-i", "anullsrc=r=8000:cl=mono", "-t", "0.05",
                   "{out}/present.wav"]
        code, r = self.call(spec=spec, command=command)
        self.assertEqual((code, r["producer_exit"], r["retry_candidates"]),
                         (1, 0, ["missing"]))

    @unittest.skipUnless(shutil.which("ffmpeg"), "FFmpeg not installed")
    def test_real_ffmpeg(self):
        spec = [{"id": "generated", "artifacts": [{"path": "clip.wav", "kind": "nonempty"}]}]
        command = ["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                   "anullsrc=r=8000:cl=mono", "-t", "0.05", "{out}/clip.wav"]
        code, r = self.call(spec=spec, command=command)
        self.assertEqual((code, r["producer_exit"]), (0, 0))
        self.assertGreater(r["inputs"][0]["artifacts"][0]["bytes"], 44)


if __name__ == "__main__":
    unittest.main()
