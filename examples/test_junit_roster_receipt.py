import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from examples.junit_roster_receipt import review


class JunitRosterTests(unittest.TestCase):
    def test_declared_only_and_exact_identity(self):
        plan=[{"classname":"fixture","name":"ok"}]
        def xml(cases):return ("<testsuites><testsuite>"+cases+"</testsuite></testsuites>").encode()
        ok='<testcase classname="fixture" name="ok"/>'
        self.assertTrue(review(plan,xml(ok))["all_required_reported_pass"])
        self.assertFalse(review(plan,xml(ok))["ordinary_execution_proven"])
        for cases,state in (("", "missing"),(ok+ok,"repeated"),
                            ('<testcase classname="fixture" name="ok"><skipped/></testcase>',"reported_not_passed")):
            result=review(plan,xml(cases))
            self.assertEqual(result["required"][0]["state"],state)
            self.assertFalse(result["all_required_reported_pass"])
        with self.assertRaises(ValueError):review(plan+plan,xml(ok))

    @unittest.skipUnless(importlib.util.find_spec("pytest"),"optional native pytest")
    def test_native_xpass_junit_and_phase_receipt_disagree(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);fixture=root/"test_fixture.py"
            fixture.write_text("import pytest\ndef test_pass(): assert True\n@pytest.mark.xfail(reason='control')\ndef test_xpass(): assert True\n",encoding="utf8")
            worker=root/"worker.py"
            repo=Path(__file__).resolve().parents[1]
            worker.write_text(
                "import json,sys,pytest\nfrom examples.required_pytest_receipt import Observer\n"
                "o=Observer(); code=int(pytest.main(['-q','--junitxml=report.xml','test_fixture.py'],plugins=[o]))\n"
                "open('phases.json','x').write(json.dumps(o.receipt(code,['test_fixture.py::test_pass','test_fixture.py::test_xpass'])))\n",
                encoding="utf8")
            env=dict(os.environ,PYTHONPATH=str(repo)+os.pathsep+os.environ.get("PYTHONPATH",""),
                     PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",PYTEST_ADDOPTS="")
            p=subprocess.run([sys.executable,str(worker)],cwd=root,env=env,capture_output=True,timeout=40)
            self.assertEqual(p.returncode,0,p.stderr)
            raw=(root/"report.xml").read_bytes()
            phases=json.loads((root/"phases.json").read_text())
            plan=[{"classname":"test_fixture","name":"test_pass"},{"classname":"test_fixture","name":"test_xpass"}]
            result=review(plan,raw)
            self.assertTrue(result["all_required_reported_pass"])
            self.assertFalse(result["ordinary_execution_proven"])
            self.assertEqual(phases["pytest_exit"],0)
            self.assertFalse(phases["matched"])
            self.assertEqual(phases["required"]["test_fixture.py::test_xpass"]["state"],"expected_failure_or_xpass")
            self.assertEqual(phases["required"]["test_fixture.py::test_pass"]["state"],"passed")
            contract=root/"approved.json";contract.write_text(json.dumps(plan),encoding="utf8")
            pin=hashlib.sha256(contract.read_bytes()).hexdigest()
            cmd=[sys.executable,"-O","-S","-B","-m","examples.junit_roster_receipt",str(contract),
                 str(root/"report.xml"),"--require-contract-sha256"]
            p=subprocess.run(cmd+[pin],cwd=repo,capture_output=True,timeout=10)
            self.assertEqual(p.returncode,0,p.stderr)
            self.assertEqual(json.loads(p.stdout),result)
            self.assertEqual(subprocess.run(cmd+["0"*64],cwd=repo,capture_output=True,timeout=10).returncode,2)
            self.assertEqual((root/"report.xml").read_bytes(),raw)
            # A second native run includes pass, skip, xfail, strict xpass,
            # setup error and a call+teardown failure. pytest emits two
            # testcase occurrences for the last logical identity.
            fixture.write_text("""import pytest
def test_pass(): assert True
@pytest.mark.skip(reason='control')
def test_skip(): pass
@pytest.mark.xfail(reason='control')
def test_xfail(): assert False
@pytest.mark.xfail(reason='control', strict=True)
def test_xpass_strict(): assert True
@pytest.fixture
def fail_setup(): raise RuntimeError('control')
def test_setup(fail_setup): pass
@pytest.fixture
def fail_teardown():
    yield
    raise RuntimeError('control')
def test_teardown(fail_teardown): assert False
""",encoding="utf8")
            p=subprocess.run([sys.executable,"-m","pytest","-q","--junitxml=controls.xml","test_fixture.py"],
                             cwd=root,env=env,capture_output=True,timeout=40)
            self.assertEqual(p.returncode,1,p.stderr)
            expected={"test_pass":"reported_pass","test_skip":"reported_not_passed",
                      "test_xfail":"reported_not_passed","test_xpass_strict":"reported_not_passed",
                      "test_setup":"reported_not_passed","test_teardown":"repeated"}
            r=review([{"classname":"test_fixture","name":n} for n in expected],(root/"controls.xml").read_bytes())
            self.assertEqual(r["testcases"],7)
            self.assertEqual({row["name"]:row["state"] for row in r["required"]},expected)
            self.assertFalse(r["all_required_reported_pass"])
