"""Install-free, fictional Batch delivery and recovery demo; no remote requests."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from examples.batch_download_gate import receive

ROOT=Path(__file__).resolve().parents[1]


def pin(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def trial():
    with TemporaryDirectory(prefix="batch-recovery-trial-") as tmp:
        root=Path(tmp).resolve()
        requests=root/"requests.jsonl"
        rows=[json.dumps({"custom_id":i,"url":"/v1/responses","body":{"input":i}},
                         ensure_ascii=False).encode()+b"\n" for i in ("one","two","three")]
        requests.write_bytes(b"".join(rows))
        def envelope(ident):
            return json.dumps({"custom_id":ident,"response":{"status_code":200,
                              "body":{"status":"completed","output":"fictional-"+ident}},
                              "error":None}).encode()+b"\n"
        one,two,three=map(envelope,("one","two","three"))
        approved=pin(requests)
        full=root/"all-results.jsonl"
        rejected=root/"must-not-exist.jsonl"
        good=receive(requests,approved,[three,one,two],full,require_responses_completed=True)
        short=receive(requests,approved,[three,one],rejected,require_responses_completed=True)
        def interrupted():
            yield three+one
            raise IOError("fictional connection closed")
        try:
            receive(requests,approved,interrupted(),rejected,require_responses_completed=True)
        except IOError:
            pass
        else:
            raise RuntimeError("interrupt should propagate")
        if not good["published"] or short["published"] or rejected.exists():
            raise RuntimeError("stream acceptance mismatch")
        # In this fictional example an operator has separately preserved an
        # incomplete download as evidence. It is not an approved delivery.
        original=root/"partial-evidence.jsonl"
        original.write_bytes(three+one)
        candidates=root/"candidate-for-review.jsonl"
        recovered=root/"separately-obtained-result.jsonl"
        recovered.write_bytes(two)
        assembled=root/"complete.jsonl"
        def cli(module,args,expect):
            proc=subprocess.run([sys.executable,"-S","-B","-m",module,*map(str,args)],
                                cwd=ROOT,capture_output=True,timeout=30)
            if proc.returncode!=expect:
                raise RuntimeError(f"{module}: expected {expect}, got {proc.returncode}: {proc.stderr!r}")
            return json.loads(proc.stdout) if proc.stdout else None
        select_args=[requests,"--require-requests-sha256",approved,
                     "--output",original,"--require-output-sha256",pin(original),
                     "--reason","unobserved","--require-responses-completed","--out",candidates]
        selected=cli("examples.batch_candidate_selection",select_args,0)
        if selected["selected_ids"]!=["two"] or selected["retry_authorized"] or candidates.read_bytes()!=rows[1]:
            raise RuntimeError("candidate mismatch")
        def assembly_args():
            args=[]
            for kind,path in (("requests",requests),("original",original),
                              ("candidates",candidates),("recovered",recovered)):
                args.extend(("--"+kind,path,"--require-"+kind+"-sha256",pin(path)))
            return args+["--require-responses-completed","--out",assembled]
        # Same count, wrong recovered identity must not replace success.
        recovered.write_bytes(one)
        cli("examples.batch_recovered_assembly",assembly_args(),1)
        if assembled.exists():
            raise RuntimeError("wrong recovery published")
        recovered.write_bytes(two)
        before={p:p.read_bytes() for p in (requests,original,candidates,recovered,full)}
        final=cli("examples.batch_recovered_assembly",assembly_args(),0)
        cli("examples.batch_recovered_assembly",assembly_args(),2)
        if assembled.read_bytes()!=one+two+three or not final["published"]:
            raise RuntimeError("assembled delivery mismatch")
        if any(p.read_bytes()!=data for p,data in before.items()):
            raise RuntimeError("source modified")
        return {"complete_stream_published":True,"short_stream_published":False,
                "interrupted_stream_published":False,"candidate_ids":["two"],
                "wrong_recovery_exit":1,"complete_recovery_exit":0,
                "existing_destination_exit":2,"preserved_originals":True,
                "final_rows":3,"retry_authorized":False,"network_requests":0}


if __name__=="__main__":
    print(json.dumps(trial(),indent=2,sort_keys=True))
