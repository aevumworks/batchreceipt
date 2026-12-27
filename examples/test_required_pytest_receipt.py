import importlib.util
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from types import SimpleNamespace

from required_pytest_receipt import Observer, PASS, parameter_digest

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


class ParamDigestTest(unittest.TestCase):
    def test_canonical_bounded_declarations(self):
        self.assertEqual(parameter_digest({"a":1,"b":True}),parameter_digest({"b":True,"a":1}))
        self.assertNotEqual(parameter_digest({"x":True}),parameter_digest({"x":1}))
        self.assertNotEqual(parameter_digest({"x":[1]}),parameter_digest({"x":(1,)}))
        for value in (object(),3.14,2**53,{"x":1},["x"*4097]):
            with self.assertRaises(ValueError):parameter_digest({"x":value})


    def test_literal_matrix_compiler_without_pytest(self):
        compiler=SCRIPT.with_name("compile_pytest_params.py")
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);source=root/"matrix.json";out=root/"approved.json"
            valid={"test_fixture.py::test_contract[boundary]":{"payload":"-1","expected":False},
                   "test_fixture.py::test_null":{"values":[None,True,1,"中文"]}}
            source.write_text(json.dumps(valid),encoding="utf8")
            original=source.read_bytes()
            command=[sys.executable,"-S","-B",str(compiler),str(source),"--out",str(out)]
            p=subprocess.run(command,capture_output=True,timeout=10)
            self.assertEqual(p.returncode,0,p.stderr)
            report=json.loads(p.stdout)
            expected={k:parameter_digest(v) for k,v in valid.items()}
            self.assertEqual(json.loads(out.read_bytes()),expected)
            self.assertEqual(report,{"node_count":2,"sha256":hashlib.sha256(out.read_bytes()).hexdigest()})
            data=out.read_bytes();self.assertEqual(subprocess.run(command,capture_output=True,timeout=10).returncode,2)
            self.assertEqual(out.read_bytes(),data);self.assertEqual(source.read_bytes(),original)
            for i,bad in enumerate(['{"a":{},"a":{}}','{"a":{"x":1,"x":2}}','{"a":{"x":1.2}}',
                                   '{"a":{"x":{"nested":1}}}','{"":{}}','[]','{}','{"a":{"x":9007199254740992}}']):
                source.write_text(bad,encoding="utf8")
                dest=root/f"bad-{i}.json"
                p=subprocess.run(command[:-1]+[str(dest)],capture_output=True,timeout=10)
                self.assertEqual(p.returncode,2,bad);self.assertFalse(dest.exists())

    def test_collection_and_runtime_observations_remain_distinct(self):
        item=SimpleNamespace(nodeid="case",callspec=SimpleNamespace(params={"x":"approved"}))
        wanted=parameter_digest(item.callspec.params)
        observer=Observer({"case":wanted},"a"*64)
        observer.runxfail=False;observer.starts["case"]=1;observer.phases["case"]=list(PASS)
        observer.record_params(item,"collection")
        observer.record_params(item,"setup");item.callspec.params["x"]="changed"
        observer.record_params(item,"call")
        self.assertFalse(observer.receipt(0,["case"])["matched"])
        self.assertEqual(observer.receipt(0,["case"])["required"]["case"]["parameter_status"],"different")
        # Even a passing test with exact declarations must not silently
        # pass the extra gate if the dispatch hook wasn't reached.
        exact=Observer({"case":wanted},"a"*64,True)
        exact.runxfail=False;exact.starts["case"]=1;exact.phases["case"]=list(PASS)
        item.callspec.params["x"]="approved"
        for phase in ("collection","setup","call"):exact.record_params(item,phase)
        verdict=lambda:exact.receipt(0,["case"])["required"]["case"]["resolved_parameter_status"]
        self.assertEqual(verdict(),"missing_or_repeated")
        item._fixtureinfo=SimpleNamespace(argnames=("x",));item.funcargs={"x":"approved"}
        exact.pytest_pyfunc_call(item);self.assertEqual(verdict(),"match")
        self.assertTrue(exact.receipt(0,["case"])["matched"])
        exact.pytest_pyfunc_call(item);self.assertEqual(verdict(),"missing_or_repeated")
        self.assertFalse(exact.receipt(0,["case"])["matched"])
        exact.resolved_observations["case"].clear();item.funcargs={}
        exact.pytest_pyfunc_call(item);self.assertEqual(verdict(),"unavailable")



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


    def test_native_resolved_parameter_substitution(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            source="""import pytest
@pytest.mark.parametrize("payload,expected",[("-1",False)],ids=["boundary"])
def test_reject(payload,expected):
    assert (payload != "-1" or __import__("os").getenv("DEFECTIVE")=="1") is expected
@pytest.fixture
def indirect(request): return request.param.upper()
@pytest.mark.parametrize("indirect",["raw"],indirect=True)
def test_indirect(indirect): assert indirect=="RAW"
"""
            conftest="""import os,pytest
@pytest.hookimpl(tryfirst=True)
def pytest_runtest_call(item):
    if os.getenv("SUBSTITUTE")=="1":
        item.funcargs["payload"]="17"
        item.funcargs["expected"]=True
"""
            (root/"test_fixture.py").write_text(source,encoding="utf8")
            (root/"conftest.py").write_text(conftest,encoding="utf8")
            ident="test_fixture.py::test_reject[boundary]"
            indirect="test_fixture.py::test_indirect[raw]"
            env=dict(os.environ,PYTEST_DISABLE_PLUGIN_AUTOLOAD="1")
            env.pop("PYTEST_ADDOPTS",None);env.pop("PYTHONOPTIMIZE",None)
            for index,(node,defective,substitute,strict,native,exit_code,resolved) in enumerate([
                (ident,False,False,True,0,0,"match"),
                (ident,True,False,True,1,1,"match"),
                (ident,True,True,False,0,0,None),
                (ident,True,True,True,0,1,"different"),
                (indirect,False,False,False,0,0,None),
                (indirect,False,False,True,0,1,"different"),
            ]):
                params={"payload":"-1","expected":False} if node==ident else {"indirect":"raw"}
                contract=root/f"contract-{index}.json";contract.write_text(json.dumps({node:parameter_digest(params)}),encoding="utf8")
                out=root/f"report-{index}.json"
                cmd=[sys.executable,"-B",str(SCRIPT),"--require",node,"--param-contract",str(contract),"--out",str(out),node]
                if strict:cmd.insert(-1,"--check-resolved-params")
                proc=subprocess.run(cmd,cwd=root,env=dict(env,DEFECTIVE=str(int(defective)),SUBSTITUTE=str(int(substitute))),
                                    capture_output=True,text=True,timeout=30)
                self.assertEqual(proc.returncode,exit_code,proc.stdout+proc.stderr)
                report=json.loads(out.read_bytes());case=report["required"][node]
                self.assertEqual(report["pytest_exit"],native);self.assertEqual(case["parameter_status"],"match")
                self.assertEqual(case.get("resolved_parameter_status"),resolved)
                self.assertEqual(case.get("resolved_parameter_observations"),1 if strict else None)

    def test_native_same_node_id_changed_parameter_case(self):
        # One literal source and explicit node ID. Environment changes only
        # the parametrized declaration, not code or observer identity.
        source="""import os
import pytest
def accepts(value): return True
@pytest.mark.parametrize("payload, expected", [("17",True)] if os.getenv("FIXTURE_CASE")=="weak" else [("-1",False)], ids=["boundary"])
def test_contract(payload, expected):
    assert accepts(payload) is expected
"""
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);fixture=root/"test_fixture.py";fixture.write_text(source,encoding="utf8")
            ident="test_fixture.py::test_contract[boundary]"
            negative=parameter_digest({"payload":"-1","expected":False})
            positive=parameter_digest({"payload":"17","expected":True})
            contract=root/"params.json"
            # Independent authorization: the negative boundary, not the
            # digest observed from a successful weak test run.
            env=dict(os.environ,PYTEST_DISABLE_PLUGIN_AUTOLOAD="1")
            env.pop("PYTEST_ADDOPTS",None);env.pop("PYTHONOPTIMIZE",None)
            before=fixture.read_bytes()
            for i,(variant,digest,status,param_status,native) in enumerate([
                ("intended",negative,1,"match",1),("weak",negative,1,"different",0),
                ("weak",positive,0,"match",0)]):
                matrix=root/f"matrix-{i}.json"
                matrix.write_text(json.dumps({ident:{"payload":"-1" if digest==negative else "17","expected":digest==positive}}),encoding="utf8")
                contract=root/f"params-{i}.json"
                compiled=subprocess.run([sys.executable,"-S","-B",str(SCRIPT.with_name("compile_pytest_params.py")),
                    str(matrix),"--out",str(contract)],capture_output=True,timeout=10)
                self.assertEqual(compiled.returncode,0,compiled.stderr)
                self.assertEqual(json.loads(contract.read_bytes()),{ident:digest})
                pin=json.loads(compiled.stdout)["sha256"]
                self.assertEqual(pin,hashlib.sha256(contract.read_bytes()).hexdigest())
                out=root/f"param-{i}.json"
                cmd=[sys.executable,"-B",str(SCRIPT),"--require",ident,"--out",str(out),
                     "--param-contract",str(contract),"--require-param-contract-sha256",pin,ident]
                proc=subprocess.run(cmd,cwd=root,env=dict(env,FIXTURE_CASE=variant),capture_output=True,text=True,timeout=30)
                self.assertEqual(proc.returncode,status,proc.stdout+proc.stderr)
                report=json.loads(out.read_text(encoding="utf8"));self.assertEqual(report["pytest_exit"],native)
                self.assertEqual(report["parameter_contract_sha256"],pin)
                self.assertEqual(report["required"][ident]["parameter_status"],param_status)
                self.assertEqual(report["required"][ident]["parameter_observation_counts"],{"collection":1,"setup":1,"call":1})
                self.assertEqual(report["matched"],status==0)
                self.assertNotIn('"payload"',out.read_text(encoding="utf8"))
            out=root/"legacy.json"
            proc=subprocess.run([sys.executable,"-B",str(SCRIPT),"--require",ident,"--out",str(out),ident],
                                cwd=root,env=dict(env,FIXTURE_CASE="weak"),capture_output=True,text=True,timeout=30)
            self.assertEqual(proc.returncode,0,proc.stdout+proc.stderr)
            self.assertTrue(json.loads(out.read_text())["matched"])
            self.assertEqual(fixture.read_bytes(),before)
            out=root/"wrong-pin.json";cmd[cmd.index("--out")+1]=str(out);cmd[cmd.index("--require-param-contract-sha256")+1]="0"*64
            proc=subprocess.run(cmd,cwd=root,env=dict(env,FIXTURE_CASE="weak"),capture_output=True,text=True,timeout=30)
            self.assertEqual(proc.returncode,2);self.assertFalse(out.exists())
