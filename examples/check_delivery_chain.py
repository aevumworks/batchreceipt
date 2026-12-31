"""Read-only combined receiver check with separate approved artifact and transport contracts."""
import argparse
import json
from pathlib import Path
import tempfile
from .try_delivery_chain import ROOT,batch,invoke


def check(pack,contract,contract_pin,manifest,manifest_pin,received):
    pack=Path(pack).resolve()
    if not (pack/"packreceipt"/"__main__.py").is_file():
        raise ValueError("trusted PackReceipt checkout required")
    contract,manifest,received=(Path(x).resolve() for x in (contract,manifest,received))
    bc,br=batch(ROOT,contract,contract_pin,received)
    with tempfile.TemporaryDirectory(prefix="receiver-chain-") as d:
        root=Path(d);out=root/"comparison.json"
        pv=invoke(pack,"-S","-B","-m","packreceipt","verify",manifest,received,
                  "--require-manifest-sha256",manifest_pin,"--html",root/"report.html","--json",out)
        if pv.returncode not in (0,1) or not out.is_file():
            raise ValueError("transport evidence unavailable")
        pr=json.loads(out.read_bytes())
    if br["artifacts_match"]!=(bc==0) or pr["matches"]!=(pv.returncode==0):
        raise ValueError("contradictory receipt")
    return {"artifact_contract_matches":bc==0,"transport_manifest_matches":pv.returncode==0,
            "both_match":bc==pv.returncode==0,"artifact_contract_sha256":contract_pin,
            "transport_manifest_sha256":manifest_pin,"automatic_publication":False}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--packreceipt-root",required=True);p.add_argument("--contract",required=True)
    p.add_argument("--contract-sha256",required=True);p.add_argument("--manifest",required=True)
    p.add_argument("--manifest-sha256",required=True);p.add_argument("--received",required=True)
    a=p.parse_args()
    try:r=check(a.packreceipt_root,a.contract,a.contract_sha256,a.manifest,a.manifest_sha256,a.received)
    except (ValueError,RuntimeError,OSError,KeyError,TypeError):
        p.exit(2,"combined receiver evidence unavailable\n")
    print(json.dumps(r,sort_keys=True));return int(not r["both_match"])


if __name__=="__main__":raise SystemExit(main())
