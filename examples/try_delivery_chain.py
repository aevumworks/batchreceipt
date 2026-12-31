"""Actual local BatchReceipt + PackReceipt delivery gates, invented files only."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def invoke(root,*args):
    env={k:v for k,v in os.environ.items() if k not in ("PYTHONPATH","PYTHONHOME")}
    # The subprocess boundary carries UTF-8 JSON and diagnostic text.
    # In particular, Windows redirected stdout may otherwise use cp1252.
    env["PYTHONIOENCODING"]="utf-8"
    return subprocess.run([sys.executable,*map(str,args)],cwd=root,env=env,capture_output=True,timeout=45)


def batch(root,contract,pin,stage,mode=None):
    if mode is None:
        args=["-I","-S","batchreceipt.py","--verify-stage","--contract",contract,
              "--require-contract-sha256",pin,"--stage",stage]
    else:
        args=["-I","-S","batchreceipt.py","--contract",contract,"--require-contract-sha256",pin,
              "--stage",stage,"--exact-stage","--",sys.executable,"-I","-S",str(root/"fixture.py"),"{out}",mode]
    r=invoke(root,*args)
    if r.returncode not in (0,1) or not r.stdout:
        raise RuntimeError("BatchReceipt evidence unavailable")
    return r.returncode,json.loads(r.stdout)


def trial(pack):
    pack=Path(pack).resolve()
    if not (pack/"packreceipt"/"__main__.py").is_file():
        raise ValueError("trusted PackReceipt source checkout required")
    rows=[]
    with tempfile.TemporaryDirectory(prefix="delivery-chain-") as d:
        # The example creates its own sandbox. Resolve its OS-provided
        # temporary-directory alias before constructing child paths.
        # PackReceipt still checks the actual sender directory strictly.
        root=Path(d).resolve(strict=True);contract=root/"approved.json"
        contract.write_bytes((ROOT/"example.json").read_bytes())
        pin=digest(contract)
        # Deliberately transport incomplete stages only inside this synthetic
        # test: a real delivery should stop at the failed sender gate.
        cases=[("complete","complete","same",0,0,0),
               ("missing_before_freeze","partial","same",1,1,0),
               ("swapped_before_freeze","swap","same",1,1,0),
               ("content_changed_in_transit","complete","content",0,0,1),
               ("missing_in_transit","complete","missing",0,1,1),
               ("extra_in_transit","complete","extra",0,1,1)]
        for name,producer,change,want_sender,want_receiver,want_pack in cases:
            case=root/name;case.mkdir();sender=case/"sender";receiver=case/"receiver"
            sc,sr=batch(ROOT,contract,pin,sender,producer)
            if sc!=want_sender or sr["producer_exit"]!=0 or sr["ok"]!=(sc==0):
                raise RuntimeError("sender gate unexpected")
            manifest=case/"manifest.json"
            scan=invoke(pack,"-S","-B","-m","packreceipt","scan",sender,"--out",manifest)
            if scan.returncode!=0:
                raise RuntimeError("sender manifest unavailable (exit "+str(scan.returncode)+"): "+
                                   scan.stderr.decode("utf-8", "backslashreplace")[:1000])
            mp=digest(manifest)
            shutil.copytree(sender,receiver)
            if change=="content":(receiver/"b.json").write_text('{"id":"b","payload":"changed"}',encoding="utf8")
            elif change=="missing":(receiver/"b.json").unlink()
            elif change=="extra":(receiver/"extra.txt").write_text("invented",encoding="utf8")
            rc,rr=batch(ROOT,contract,pin,receiver)
            out=case/"pack.json";html=case/"pack.html"
            pv=invoke(pack,"-S","-B","-m","packreceipt","verify",manifest,receiver,
                      "--require-manifest-sha256",mp,"--html",html,"--json",out)
            if pv.returncode!=want_pack or rc!=want_receiver or rr["artifacts_match"]!=(rc==0):
                raise RuntimeError("receiver gate unexpected: "+name)
            pr=json.loads(out.read_bytes())
            if pr["matches"]!=(pv.returncode==0) or digest(manifest)!=mp or digest(contract)!=pin:
                raise RuntimeError("receipt pin or verdict mismatch")
            combined=invoke(ROOT,"-S","-B","-m","examples.check_delivery_chain",
                            "--packreceipt-root",pack,"--contract",contract,"--contract-sha256",pin,
                            "--manifest",manifest,"--manifest-sha256",mp,"--received",receiver)
            if combined.returncode!=int(rc!=0 or pv.returncode!=0):
                raise RuntimeError("combined CLI verdict differs")
            cr=json.loads(combined.stdout)
            if cr["artifact_contract_matches"]!=(rc==0) or cr["transport_manifest_matches"]!=(pv.returncode==0):
                raise RuntimeError("combined CLI loses receipt distinction")
            rows.append({"case":name,"producer_exit":sr["producer_exit"],
                         "sender_batch_exit":sc,"receiver_batch_exit":rc,"transport_pack_exit":pv.returncode,
                         "all_three_match":sc==rc==pv.returncode==0,
                         "pack_counts":pr["counts"]})
            if name=="complete":
                wrong=invoke(pack,"-S","-B","-m","packreceipt","verify",manifest,receiver,
                       "--require-manifest-sha256","0"*64,"--html",case/"wrong.html")
                if wrong.returncode!=2:raise RuntimeError("unapproved transport digest accepted")
                for wrong_contract,wrong_manifest in (("0"*64,mp),(pin,"0"*64)):
                    rejected=invoke(ROOT,"-S","-B","-m","examples.check_delivery_chain",
                                    "--packreceipt-root",pack,"--contract",contract,"--contract-sha256",wrong_contract,
                                    "--manifest",manifest,"--manifest-sha256",wrong_manifest,"--received",receiver)
                    if rejected.returncode!=2 or rejected.stdout:
                        raise RuntimeError("combined CLI accepted an unapproved digest")
        if sum(row["all_three_match"] for row in rows)!=1:
            raise RuntimeError("combined gate mismatch")
    return {"scope":"invented_local_delivery_two_independent_contracts","cases":rows,
            "wrong_manifest_pin_refused":True,"automatic_publication":False}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--packreceipt-root",required=True,type=Path)
    print(json.dumps(trial(p.parse_args().packreceipt_root),indent=2,sort_keys=True))
