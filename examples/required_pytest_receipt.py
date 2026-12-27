"""Record actual ordinary pytest passes for explicitly required node IDs.

Only use with trusted tests and configuration. Requires pytest.
"""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
import re
from pathlib import Path
import sys


PASS = (("setup", "passed", False), ("call", "passed", False),
        ("teardown", "passed", False))


def parameter_digest(params):
    """Bounded canonical declaration fingerprint; never call object repr."""
    limit=0
    def encode(value,depth=0):
        nonlocal limit
        limit+=1
        if limit>1024 or depth>6:raise ValueError("parameter budget")
        kind=type(value)
        if value is None:return ["null"]
        if kind is bool:return ["bool",value]
        if kind is int and -(2**53-1)<=value<=2**53-1:return ["int",value]
        if kind is str and len(value)<=4096:return ["str",value]
        if kind in (list,tuple):
            if len(value)>128:raise ValueError("parameter sequence budget")
            return ["list" if kind is list else "tuple",[encode(v,depth+1) for v in value]]
        raise ValueError("unsupported parameter value type")
    if type(params) is not dict or len(params)>128 or any(type(k) is not str or not 1<=len(k)<=128 for k in params):
        raise ValueError("unsupported parameter mapping")
    encoded=[[k,encode(params[k])] for k in sorted(params)]
    raw=json.dumps(encoded,ensure_ascii=True,separators=(",",":")).encode("ascii")
    if len(raw)>256*1024:raise ValueError("parameter byte budget")
    return hashlib.sha256(raw).hexdigest()


def load_param_contract(path,required,pin):
    with path.open("rb") as stream:raw=stream.read(256*1024+1)
    if not raw or len(raw)>256*1024:raise ValueError("contract byte budget")
    digest=hashlib.sha256(raw).hexdigest()
    if pin is not None and pin!=digest:raise ValueError("approved parameter contract SHA-256 mismatch")
    def unique(pairs):
        out={}
        for key,val in pairs:
            if key in out:raise ValueError("duplicate contract key")
            out[key]=val
        return out
    table=json.loads(raw.decode("utf8"),object_pairs_hook=unique)
    if not isinstance(table,dict) or set(table)!=set(required) or len(table)>128 or any(
            not isinstance(v,str) or not re.fullmatch(r"[a-f0-9]{64}",v) for v in table.values()):
        raise ValueError("exact required node parameter digest roster needed")
    return table,digest


class Observer:
    def __init__(self,param_contract=None,contract_sha256=None,check_resolved=False):
        self.starts = Counter()
        self.phases = defaultdict(list)
        self.runxfail = None
        self.python_optimize = sys.flags.optimize
        self.assertion_mode = None
        self.param_contract=param_contract
        self.contract_sha256=contract_sha256
        self.param_observations=defaultdict(lambda:defaultdict(list))
        self.check_resolved=check_resolved
        self.resolved_observations=defaultdict(list)

    def pytest_configure(self, config):
        self.runxfail = bool(config.getoption("runxfail"))
        self.assertion_mode = config.getoption("assertmode")

    def record_params(self,item,phase):
        if self.param_contract is None or item.nodeid not in self.param_contract:return
        try:digest=parameter_digest(getattr(getattr(item,"callspec",None),"params",{}))
        except ValueError:digest=None
        self.param_observations[item.nodeid][phase].append(digest)

    def pytest_collection_finish(self,session):
        for item in session.items:self.record_params(item,"collection")

    def pytest_runtest_setup(self,item):
        self.record_params(item,"setup")

    def pytest_runtest_call(self,item):
        self.record_params(item,"call")

    def pytest_pyfunc_call(self,pyfuncitem):
        # This observes selected materialized arguments at the ordinary
        # Python function dispatch hook, not the function's internal logic.
        if not self.check_resolved or pyfuncitem.nodeid not in self.param_contract:return
        try:
            declared=getattr(getattr(pyfuncitem,"callspec",None),"params",{})
            names=set(declared)
            # Only approve a declaration when every parameter name is
            # present in the actual named test function's fixture arguments.
            if not names.issubset(pyfuncitem._fixtureinfo.argnames):raise ValueError("not a function argument")
            digest=parameter_digest({name:pyfuncitem.funcargs[name] for name in names})
        except (ValueError,KeyError,TypeError,AttributeError):
            digest=None
        self.resolved_observations[pyfuncitem.nodeid].append(digest)

    def pytest_runtest_logstart(self, nodeid, location):
        self.starts[nodeid] += 1

    def pytest_runtest_logreport(self, report):
        self.phases[report.nodeid].append(
            (report.when, report.outcome, hasattr(report, "wasxfail")))

    def receipt(self, suite_exit, required):
        if not required or len(set(required)) != len(required) or any(not x.strip() for x in required):
            raise ValueError("require distinct nonblank node IDs")
        cases = {}
        for ident in required:
            starts = self.starts[ident]
            phases = self.phases[ident]
            if starts == 0 and not phases:
                state = "missing"
            elif starts > 1:
                state = "repeated"
            elif starts == 1 and tuple(phases) == PASS:
                state = "passed"
            elif any(x[2] for x in phases):
                state = "expected_failure_or_xpass"
            elif any(x[1] == "skipped" for x in phases):
                state = "skipped"
            else:
                state = "not_passed"
            cases[ident] = {"state": state, "starts": starts, "phases": phases}
            if self.param_contract is not None:
                observed=self.param_observations[ident]
                wanted=self.param_contract[ident]
                phase_names=("collection","setup","call")
                phase_counts={p:len(observed[p]) for p in phase_names}
                if any(None in observed[p] for p in phase_names):parameter_status="unavailable"
                elif any(len(observed[p])!=1 for p in phase_names):parameter_status="missing_or_repeated"
                elif any(observed[p][0]!=wanted for p in phase_names):parameter_status="different"
                else:parameter_status="match"
                cases[ident]["parameter_status"]=parameter_status
                cases[ident]["parameter_observation_counts"]=phase_counts
                if self.check_resolved:
                    resolved=self.resolved_observations[ident]
                    cases[ident]["resolved_parameter_status"]=("unavailable" if None in resolved else
                        "missing_or_repeated" if len(resolved)!=1 else
                        "match" if resolved[0]==wanted else "different")
                    cases[ident]["resolved_parameter_observations"]=len(resolved)
        matched = (self.python_optimize == 0 and suite_exit == 0 and self.runxfail is False and
                   all(case["state"] == "passed" and (self.param_contract is None or case["parameter_status"]=="match") for case in cases.values()) and
                   (not self.check_resolved or all(case["resolved_parameter_status"]=="match" for case in cases.values())))
        return {"matched": matched, "pytest_exit": suite_exit,
                "runxfail": self.runxfail,"python_optimize":self.python_optimize,
                "assertion_mode":self.assertion_mode,"runtime_preflight_passed":self.python_optimize==0,
                "parameter_contract_sha256":self.contract_sha256,"required": cases}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--require", action="append", required=True,
                        help="exact pytest node ID; repeat for additional required tests")
    parser.add_argument("--out", type=Path, required=True, help="new JSON report file")
    parser.add_argument("--param-contract",type=Path,help="independent required-node parameter digest mapping")
    parser.add_argument("--require-param-contract-sha256",help="independently retained exact contract SHA-256")
    parser.add_argument("--check-resolved-params",action="store_true",help="also require same literal selected function arguments at pytest dispatch hook")
    parser.add_argument("selectors", nargs="+", help="trusted test paths or pytest node selectors")
    args = parser.parse_args(argv)
    if (len(set(args.require)) != len(args.require) or
            any(not ident.strip() for ident in args.require)):
        parser.error("required IDs must be distinct and nonblank")
    if any(not value or value.startswith("-") for value in args.selectors):
        parser.error("selectors must be paths or node IDs, not pytest options")
    if args.out.exists() or not args.out.parent.is_dir():
        parser.error("report must be a new file in an existing directory")
    if args.require_param_contract_sha256 is not None and (args.param_contract is None or not re.fullmatch(r"[a-f0-9]{64}",args.require_param_contract_sha256)):
        parser.error("valid SHA-256 requires a parameter contract")
    if args.check_resolved_params and args.param_contract is None:
        parser.error("resolved parameter checking requires a parameter contract")
    try:
        contract,pin=(None,None) if args.param_contract is None else load_param_contract(args.param_contract,args.require,args.require_param_contract_sha256)
    except (OSError,ValueError,TypeError,RecursionError):
        parser.exit(2,"parameter contract unavailable\n")
    observer = Observer(contract,pin,args.check_resolved_params)
    # Not an assert: Python's optimized interpreter can erase ordinary
    # assertions in imported helpers even when pytest rewrites test modules.
    if observer.python_optimize != 0:
        code = None
    else:
        try:
            import pytest
        except ImportError:
            parser.exit(2, "pytest is not installed\n")
        code = int(pytest.main(args.selectors, plugins=[observer]))
    result = observer.receipt(code, args.require)
    # Write separately from test stdout. Refuse to overwrite any file.
    try:
        with args.out.open("x", encoding="utf-8") as stream:
            json.dump(result, stream, indent=2, sort_keys=True)
            stream.write("\n")
    except OSError as exc:
        print(f"Cannot write receipt: {exc}", file=sys.stderr)
        return 2
    if not result["runtime_preflight_passed"]:
        print("Required-test evidence unavailable: optimized Python is not admitted.",file=sys.stderr)
        return 2
    return 0 if result["matched"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
