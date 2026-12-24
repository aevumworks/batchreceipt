import json
import subprocess
import sys
from pathlib import Path
import tempfile
import unittest

from examples.batch_id_receipt import reconcile
from batchreceipt import inspect_jsonl


def output(ident, status=200):
    return {"custom_id": ident, "response": {"status_code": status}, "error": None}


class BatchIDReceiptTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.requests = self.write("requests", [{"custom_id": x} for x in ("a", "b", "c")])

    def write(self, name, rows):
        path = self.root / name
        path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
        return path

    def test_reordered_success_and_recorded_failure(self):
        good = self.write("output", [output("c"), output("a"), output("b")])
        self.assertTrue(reconcile(self.requests, good)["all_succeeded"])
        partial = self.write("output", [output("c"), output("a")])
        errors = self.write("errors", [{"custom_id": "b", "response": None,
                                         "error": {"code": "fictional_failure"}}])
        result = reconcile(self.requests, partial, errors)
        self.assertTrue(result["accounted"])
        self.assertFalse(result["all_succeeded"])
        self.assertEqual(result["recorded_failures"], ["b"])

    def test_same_count_duplicate_and_unexpected(self):
        rows = self.write("output", [output("a"), output("a"), output("x")])
        self.assertEqual(inspect_jsonl(rows, {"expected_rows": 3}), "ok")
        result = reconcile(self.requests, rows)
        self.assertEqual(result["request_count"], result["observed_count"])
        self.assertEqual(result["duplicates"], ["a"])
        self.assertEqual(result["unexpected"], ["x"])
        self.assertEqual(result["unobserved"], ["b", "c"])
        self.assertEqual(result["succeeded"], [])
        self.assertFalse(result["accounted"])

    def test_cross_file_duplicate_and_non_success_envelope(self):
        rows = self.write("output", [output("a"), output("b", 429), output("c")])
        errors = self.write("errors", [{"custom_id": "a"}])
        result = reconcile(self.requests, rows, errors)
        self.assertEqual(result["duplicates"], ["a"])
        self.assertEqual(result["unclassified_outputs"], ["b"])
        self.assertEqual(result["succeeded"], ["c"])
        self.assertFalse(result["accounted"])

    def test_invalid_input_and_missing_file(self):
        bad = self.write("requests", [{"custom_id": "a"}, {"custom_id": "a"}])
        with self.assertRaises(ValueError):
            reconcile(bad)
        valid = self.write("requests", [{"custom_id": "a"}])
        self.assertEqual(reconcile(valid)["unobserved"], ["a"])
        with self.assertRaises(OSError):
            reconcile(valid, self.root / "absent")


    def test_actual_local_cli_status_and_no_mutation(self):
        out = self.write("output", [output("a"), output("a"), output("x")])
        original = out.read_bytes()
        proc = subprocess.run([sys.executable, "-m", "examples.batch_id_receipt",
                               str(self.requests), "--output", str(out)],
                              cwd=Path(__file__).resolve().parents[1],
                              text=True, capture_output=True)
        self.assertEqual(proc.returncode, 1, proc.stderr)
        self.assertEqual(json.loads(proc.stdout)["unobserved"], ["b", "c"])
        self.assertEqual(out.read_bytes(), original)

    def test_responses_completion_is_distinct_from_http_success(self):
        requests = self.write("requests", [
            {"custom_id": name, "url": "/v1/responses"}
            for name in ("a", "b", "c")])
        rows = []
        for ident, status in (("a", "completed"), ("b", "incomplete"), ("c", None)):
            row = output(ident)
            row["response"]["body"] = {"status": status}
            rows.append(row)
        out = self.write("output", rows)
        self.assertTrue(reconcile(requests, out)["all_succeeded"])
        strict = reconcile(requests, out, require_responses_completed=True)
        self.assertTrue(strict["accounted"])
        self.assertFalse(strict["all_succeeded"])
        self.assertEqual(strict["succeeded"], ["a"])
        self.assertEqual(strict["responses_not_completed"], ["b", "c"])
        proc = subprocess.run([sys.executable, "-m", "examples.batch_id_receipt",
                               str(requests), "--output", str(out),
                               "--require-responses-completed"],
                              cwd=Path(__file__).resolve().parents[1],
                              text=True, capture_output=True)
        self.assertEqual(proc.returncode, 1, proc.stderr)
        self.assertEqual(json.loads(proc.stdout), strict)

    def test_completion_flag_refuses_other_endpoint(self):
        requests = self.write("requests", [{"custom_id": "a", "url": "/v1/embeddings"}])
        with self.assertRaises(ValueError):
            reconcile(requests, require_responses_completed=True)

    def test_scale_replay_small_fixture(self):
        from examples.batch_id_scale_replay import replay
        report = replay(20)
        self.assertEqual(report["valid"]["succeeded_count"], 20)
        self.assertEqual(report["same_count_wrong"]["succeeded_count"], 17)
        self.assertEqual(report["mixed"]["succeeded_count"], 17)
        self.assertTrue(report["mixed"]["accounted"])
