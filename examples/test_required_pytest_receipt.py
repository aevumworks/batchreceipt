import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from types import SimpleNamespace

from required_pytest_receipt import Observer, PASS

SCRIPT = Path(__file__).with_name("required_pytest_receipt.py").resolve()
FIXTURE = """import pytest
def test_ok(): assert True
@pytest.mark.skip(reason="control")
def test_skip(): pass
@pytest.mark.xfail(reason="control")
def test_xfail(): assert False
@pytest.mark.xfail(reason="control")
def test_xpass(): assert True
@pytest.mark.xfail(reason="control", strict=True)
def test_xpass_strict(): assert True
@pytest.fixture
def broken_setup(): raise RuntimeError("control")
def test_setup_error(broken_setup): pass
@pytest.fixture
def broken_teardown():
    yield
    raise RuntimeError("control")
def test_teardown_error(broken_teardown): pass
"""


class ReceiptObserverTest(unittest.TestCase):
    def test_observer_requires_one_complete_actual_pass(self):
        observer = Observer()
        observer.runxfail = False
        for invalid in ([], ["a", "a"], [" "]):
            with self.assertRaises(ValueError):
                observer.receipt(0, invalid)
        self.assertFalse(observer.receipt(0, ["a"])["matched"])
        observer.pytest_runtest_logstart("a", None)
        observer.phases["a"] = list(PASS[:2])
        self.assertFalse(observer.receipt(0, ["a"])["matched"])
        observer.phases["a"] = list(PASS)
        self.assertTrue(observer.receipt(0, ["a"])["matched"])
        self.assertFalse(observer.receipt(1, ["a"])["matched"])
        observer.pytest_runtest_logstart("a", None)
        self.assertEqual(observer.receipt(0, ["a"])["required"]["a"]["state"], "repeated")
        self.assertFalse(observer.receipt(0, ["a"])["matched"])
        observer.runxfail = True
        observer.starts["a"] = 1
        self.assertFalse(observer.receipt(0, ["a"])["matched"])

    def test_xpass_marker_cannot_become_ordinary_pass(self):
        observer = Observer()
        observer.runxfail = False
        observer.pytest_runtest_logstart("a", None)
        for when, outcome, _ in PASS:
            attrs = {"nodeid": "a", "when": when, "outcome": outcome}
            if when == "call":
                attrs["wasxfail"] = "control"
            observer.pytest_runtest_logreport(SimpleNamespace(**attrs))
        self.assertEqual(observer.receipt(0, ["a"])["required"]["a"]["state"],
                         "expected_failure_or_xpass")
        self.assertFalse(observer.receipt(0, ["a"])["matched"])


@unittest.skipUnless(importlib.util.find_spec("pytest"), "optional pytest unavailable")
class ActualPytestReceiptTest(unittest.TestCase):
    def test_native_situations(self):
        cases = [
            ("ok", "ok", "", 0, 0, "passed"),
            ("skip", "skip", "", 0, 1, "skipped"),
            ("xfail", "xfail", "", 0, 1, "expected_failure_or_xpass"),
            ("xpass", "xpass", "", 0, 1, "expected_failure_or_xpass"),
            ("xpass_strict", "xpass_strict", "", 1, 1, "not_passed"),
            ("setup_error", "setup_error", "", 1, 1, "not_passed"),
            ("teardown_error", "teardown_error", "", 1, 1, "not_passed"),
            ("missing", "ok", "", 0, 1, "missing"),
            ("ok", "ok", "--collect-only", 0, 1, "missing"),
            ("xpass", "xpass", "--runxfail", 0, 1, "passed"),
        ]
        env = dict(os.environ, PYTEST_DISABLE_PLUGIN_AUTOLOAD="1")
        env.pop("PYTEST_ADDOPTS", None)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "test_fixture.py").write_text(FIXTURE, encoding="utf-8")
            for index, (required, selected, options, native, receipt, state) in enumerate(cases):
                with self.subTest(required=required, options=options):
                    (root / "pytest.ini").write_text("[pytest]\naddopts = " + options + "\n",
                                                    encoding="utf-8")
                    out = root / f"receipt-{index}.json"
                    ident = f"test_fixture.py::test_{required}"
                    result = subprocess.run([sys.executable, str(SCRIPT), "--require", ident,
                                             "--out", str(out), f"test_fixture.py::test_{selected}"],
                                            cwd=root, env=env, capture_output=True, text=True,
                                            timeout=30)
                    self.assertEqual(result.returncode, receipt, result.stdout + result.stderr)
                    data = json.loads(out.read_text(encoding="utf-8"))
                    self.assertEqual(data["pytest_exit"], native)
                    self.assertEqual(data["required"][ident]["state"], state)
                    self.assertEqual(data["matched"], receipt == 0)
                    self.assertEqual(data["runxfail"], options == "--runxfail")


    def test_native_optimized_helper_can_appear_to_pass(self):
        cases=[
            ("direct",False,"rewrite",1),("direct",True,"rewrite",1),
            ("direct",True,"plain",0),("helper",False,"rewrite",1),
            ("helper",True,"rewrite",0),("helper",True,"plain",0),
        ]
        env=dict(os.environ,PYTEST_DISABLE_PLUGIN_AUTOLOAD="1")
        env.pop("PYTEST_ADDOPTS",None);env.pop("PYTHONOPTIMIZE",None)
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/"test_fixture.py").write_text("from pathlib import Path\nPath('collected').write_text('yes')\nfrom helper import check\ndef test_direct(): assert False\ndef test_helper(): check()\n",encoding="utf8")
            (root/"helper.py").write_text("def check(): assert False\n",encoding="utf8")
            for index,(test,optimized,mode,native) in enumerate(cases):
                ident=f"test_fixture.py::test_{test}"
                options=dict(env,PYTEST_ADDOPTS="--assert="+mode)
                prefix=[sys.executable]+(["-O"] if optimized else [])+["-B"]
                direct=subprocess.run(prefix+["-m","pytest",ident],cwd=root,env=options,
                                      capture_output=True,text=True,timeout=30)
                self.assertEqual(direct.returncode,native,direct.stdout+direct.stderr)
                marker=root/"collected";self.assertTrue(marker.exists());marker.unlink()
                out=root/f"receipt-{index}.json"
                result=subprocess.run(prefix+[str(SCRIPT),"--require",ident,"--out",str(out),ident],
                                      cwd=root,env=options,capture_output=True,text=True,timeout=30)
                self.assertEqual(result.returncode,2 if optimized else 1,result.stdout+result.stderr)
                report=json.loads(out.read_text(encoding="utf8"))
                self.assertFalse(report["matched"])
                self.assertEqual(report["python_optimize"],int(optimized))
                self.assertEqual(report["runtime_preflight_passed"],not optimized)
                self.assertEqual(report["pytest_exit"],None if optimized else native)
                self.assertEqual(report["assertion_mode"],None if optimized else mode)
                self.assertEqual(marker.exists(),not optimized)
                if optimized:self.assertEqual(report["required"][ident]["starts"],0)
            # The environment-controlled optimization path must also stop before collection.
            marker.unlink(missing_ok=True)
            out=root/"env.json"
            result=subprocess.run([sys.executable,"-B",str(SCRIPT),"--require",ident,"--out",str(out),ident],
                                  cwd=root,env=dict(env,PYTHONOPTIMIZE="1"),capture_output=True,timeout=30)
            self.assertEqual(result.returncode,2)
            self.assertFalse(marker.exists())
            self.assertEqual(json.loads(out.read_text())["python_optimize"],1)
