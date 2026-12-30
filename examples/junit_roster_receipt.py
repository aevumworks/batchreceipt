"""Review declared JUnit testcase identities/statuses, not actual test phases."""
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET

MAX_XML=8*1024*1024
MAX_CONTRACT=128*1024


def unique(pairs):
    d={}
    for k,v in pairs:
        if k in d:raise ValueError("duplicate member")
        d[k]=v
    return d


def name(value):
    if not isinstance(value,str) or not 1<=len(value)<=1024:
        raise ValueError("nonempty exact identity required")
    return value


def identities(plan):
    if not isinstance(plan,list) or not 1<=len(plan)<=512:
        raise ValueError("bounded required roster")
    result=[]
    for row in plan:
        if not isinstance(row,dict) or set(row)!={"classname","name"}:
            raise ValueError("explicit XML identity required")
        result.append((name(row["classname"]),name(row["name"])))
    if len(set(result))!=len(result):raise ValueError("duplicate required identity")
    return result


def review(plan,raw):
    required=identities(plan)
    if not isinstance(raw,bytes) or not 1<=len(raw)<=MAX_XML:
        raise ValueError("bounded XML required")
    # Scope is ordinary trusted XML reports, without DTD declarations.
    text=raw.decode("utf8")
    if "<!DOCTYPE" in text.upper() or "<!ENTITY" in text.upper():
        raise ValueError("unsupported XML declaration")
    root=ET.fromstring(text)
    if root.tag=="testsuite":suites=[root]
    elif root.tag=="testsuites" and all(n.tag=="testsuite" for n in root):suites=list(root)
    else:raise ValueError("unsupported report layout")
    observed=defaultdict(list);count=0
    for suite in suites:
        if any(n.tag not in ("testcase","properties","system-out","system-err") for n in suite):
            raise ValueError("unsupported suite child")
        for case in suite.findall("testcase"):
            count+=1
            if count>100000:raise ValueError("testcase budget")
            key=(name(case.get("classname")),name(case.get("name")))
            children={n.tag for n in case}
            statuses=children&{"failure","error","skipped"}
            if statuses:
                state="reported_not_passed"
            elif children-{"properties","system-out","system-err"}:
                state="unavailable"
            else:
                state="reported_pass"
            observed[key].append(state)
    rows=[]
    for klass,test in required:
        states=observed.get((klass,test),[])
        state="missing" if not states else "repeated" if len(states)!=1 else states[0]
        rows.append({"classname":klass,"name":test,"state":state})
    return {"scope":"junit_declared_required_testcases_only",
            "all_required_reported_pass":all(r["state"]=="reported_pass" for r in rows),
            "ordinary_execution_proven":False,"testcases":count,"required":rows}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("contract",type=Path);p.add_argument("report",type=Path)
    p.add_argument("--require-contract-sha256",required=True)
    a=p.parse_args()
    try:
        with a.contract.open("rb") as f:plan=f.read(MAX_CONTRACT+1)
        if len(plan)>MAX_CONTRACT or hashlib.sha256(plan).hexdigest()!=a.require_contract_sha256:
            raise ValueError("contract pin")
        with a.report.open("rb") as f:raw=f.read(MAX_XML+1)
        result=review(json.loads(plan.decode("utf8"),object_pairs_hook=unique),raw)
    except (OSError,ValueError,TypeError,RecursionError,ET.ParseError):
        p.exit(2,"JUnit evidence unavailable\n")
    print(json.dumps(result,sort_keys=True));return int(not result["all_required_reported_pass"])


if __name__=="__main__":raise SystemExit(main())
