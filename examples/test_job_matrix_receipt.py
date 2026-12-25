import copy
import unittest
from examples.job_matrix_receipt import audit

def fixture():
    contract = {"run_id": 7, "jobs": {"linux": ["core", "integration"], "mac": ["core"]}}
    jobs = {"total_count": 2, "jobs": [
        {"id": 101, "run_id": 7, "name": "linux", "status": "completed",
         "conclusion": "success", "steps": [
             {"name": name, "status": "completed", "conclusion": "success"}
             for name in ("core", "integration")]},
        {"id": 102, "run_id": 7, "name": "mac", "status": "completed",
         "conclusion": "success", "steps": [
             {"name": "core", "status": "completed", "conclusion": "success"}]}
    ]}
    return contract, jobs

class JobMatrixTests(unittest.TestCase):
    def test_complete_and_reordered(self):
        c, j = fixture()
        self.assertTrue(audit(c, j)["matched"])
        j["jobs"].reverse()
        self.assertTrue(audit(c, j)["matched"])

    def test_green_job_can_skip_required_step(self):
        c, j = fixture()
        j["jobs"][0]["steps"][1]["conclusion"] = "skipped"
        r = audit(c, j)
        self.assertFalse(r["matched"])
        self.assertEqual(r["jobs"]["linux"]["steps"]["integration"], "not_passed")

    def test_cancelled_and_missing(self):
        c, j = fixture()
        j["jobs"][1]["conclusion"] = "cancelled"
        self.assertFalse(audit(c, j)["matched"])
        j["jobs"].pop()
        j["total_count"] = 1
        self.assertEqual(audit(c, j)["jobs"]["mac"]["job"], "missing")

    def test_duplicate_names_and_unexpected(self):
        c, j = fixture()
        j["jobs"][1]["name"] = "linux"
        r = audit(c, j)
        self.assertEqual(r["jobs"]["linux"]["job"], "ambiguous")
        self.assertFalse(r["matched"])
        j["jobs"][1]["name"] = "other"
        self.assertEqual(audit(c, j)["unexpected_jobs"], ["other"])

    def test_duplicate_step_and_missing_step(self):
        c, j = fixture()
        j["jobs"][0]["steps"].append(copy.deepcopy(j["jobs"][0]["steps"][0]))
        self.assertEqual(audit(c, j)["jobs"]["linux"]["steps"]["core"], "ambiguous")
        j["jobs"][0]["steps"] = []
        self.assertEqual(audit(c, j)["jobs"]["linux"]["steps"]["integration"], "missing")

    def test_wrong_run_truncated_record_duplicate_id(self):
        c, j = fixture()
        for edit in (lambda x: x["jobs"][0].update(run_id=8),
                     lambda x: x.update(total_count=3),
                     lambda x: x["jobs"][0].update(id=102)):
            broken = copy.deepcopy(j)
            edit(broken)
            with self.assertRaises(ValueError):
                audit(c, broken)
