"""Run the installed console entry point from outside the source checkout."""
from importlib.metadata import version
import json
import hashlib
import csv
from pathlib import Path
import shutil
import subprocess
import struct
import sys
import tempfile

SOURCE = Path(__file__).resolve().parents[1]


def main():
    command = shutil.which("batchreceipt")
    if not command:
        raise RuntimeError("install the source distribution first")
    declared_version = subprocess.run([command, "--version"], capture_output=True,
                                      text=True, check=True).stdout.strip()
    if declared_version != version("batchreceipt"):
        raise RuntimeError("installed CLI and package metadata versions disagree")
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        trial = subprocess.run([command, "--demo"], cwd=work,
                               capture_output=True, text=True, check=True)
        if not json.loads(trial.stdout)["demo_ok"] or any(work.iterdir()):
            raise RuntimeError("installed demo failed or wrote to the working directory")
        recovery_demo = subprocess.run([command, "--demo-recovery"], cwd=work,
                                       capture_output=True, text=True, check=True)
        if not json.loads(recovery_demo.stdout)["demo_ok"] or any(work.iterdir()):
            raise RuntimeError("installed recovery demo failed or wrote to working directory")
        print("Installed CLI: recovery demo verified in an unrelated empty directory.")
        multi_raw=b"Group,A,A\n,qty,cost\nr0,001\nr1,002,003\n"
        multi_pin=hashlib.sha256(multi_raw).hexdigest()
        multi_source=work/"multiheader.csv";multi_source.write_bytes(multi_raw)
        multi_out=work/"multiheader-padded.csv"
        pad_cmd=[command,"--pad-multiheader-csv",str(multi_source),str(multi_out),"--source-sha256",multi_pin]
        verify_cmd=[command,"--verify-multiheader-csv",str(multi_source),str(multi_out),"--source-sha256",multi_pin]
        first=subprocess.run(pad_cmd,cwd=work,capture_output=True,text=True,check=True)
        padded=multi_out.read_bytes()
        if (not json.loads(first.stdout)["matched"] or
            subprocess.run(pad_cmd,cwd=work,capture_output=True).returncode!=2 or
            multi_out.read_bytes()!=padded):
            raise RuntimeError("installed multiheader padding/exclusivity failed")
        verified=subprocess.run(verify_cmd,cwd=work,capture_output=True,text=True,check=True)
        if not json.loads(verified.stdout)["matched"]:raise RuntimeError("installed multiheader receipt failed")
        multi_out.write_bytes(padded.replace(b"003",b""))
        changed=subprocess.run(verify_cmd,cwd=work,capture_output=True,text=True)
        if changed.returncode!=1 or json.loads(changed.stdout)["changed_cells"]!=1 or multi_source.read_bytes()!=multi_raw:
            raise RuntimeError("installed multiheader negative control failed")
        print("Installed CLI: multiheader CSV padding and literal verification passed.")

        idx_source=work/"implicit.csv";idx_source.write_bytes(b"a,b\n-,1,-\ny,-,4\n")
        idx_plan=work/"idx-plan.json";idx_plan.write_text(json.dumps({"index_name":"id","columns":["a","b"],"null_values":{"a":["-"]}}),encoding="utf8")
        idx_observed=work/"idx-observed.json";idx_observed.write_text(json.dumps({"columns":["a","b"],"index":["-","y"],"values":[["1","-"],[None,"4"]]}),encoding="utf8")
        idx_out=work/"explicit.csv"
        idx_pins=["--require-source-sha256",hashlib.sha256(idx_source.read_bytes()).hexdigest(),"--require-plan-sha256",hashlib.sha256(idx_plan.read_bytes()).hexdigest()]
        norm=[command,"--normalize-index-csv",str(idx_source),str(idx_plan),str(idx_out),*idx_pins]
        check=[command,"--verify-index-csv",str(idx_source),str(idx_plan),str(idx_observed),*idx_pins]
        normalized=subprocess.run(norm,cwd=work,capture_output=True,text=True,check=True)
        verified=subprocess.run(check,cwd=work,capture_output=True,text=True,check=True)
        if not json.loads(normalized.stdout)["matched"] or not json.loads(verified.stdout)["matched"] or idx_out.read_bytes()!=b"id,a,b\r\n-,1,-\r\ny,-,4\r\n":
            raise RuntimeError("installed leading index control failed")
        if subprocess.run(norm,cwd=work,capture_output=True).returncode!=2:
            raise RuntimeError("installed leading index overwrite was not refused")
        idx_observed.write_text(json.dumps({"columns":["a","b"],"index":[None,"y"],"values":[["1",None],[None,"4"]]}),encoding="utf8")
        changed=subprocess.run(check,cwd=work,capture_output=True,text=True)
        if changed.returncode!=1 or json.loads(changed.stdout)["index_differences"]!=1:
            raise RuntimeError("installed leading index mismatch was not detected")
        print("Installed CLI: explicit CSV index and column null receipt passed.")

        # Minimal synthetic BigTIFF metadata, not a decoded image.
        tif=work/"container.tif"
        raw=b"II"+struct.pack("<HHHQ",43,8,0,16)+struct.pack("<QHHQH6xQ",1,259,3,1,32946,0)
        tif.write_bytes(raw)
        for kind,codec,status in (("bigtiff","32946",0),("classic","32946",1),("bigtiff","8",1)):
            trial=subprocess.run([command,"--verify-tiff-container",str(tif),"--container",kind,
                                  "--compression",codec],cwd=work,capture_output=True,text=True)
            if trial.returncode!=status or json.loads(trial.stdout)["matched"]!=(status==0):
                raise RuntimeError("installed TIFF container receipt mismatch")
        if tif.read_bytes()!=raw:
            raise RuntimeError("installed TIFF container checker modified source")
        print("Installed CLI: TIFF container and exact compression check passed.")


        from zipfile import ZipFile
        sheet_plan=work/"sheet-plan.json"
        sheet_bytes=b'{"sheet":"Report","start_row":0,"start_col":0,"data_rows":1,"columns":27}'
        sheet_plan.write_bytes(sheet_bytes);sheet_pin=hashlib.sha256(sheet_bytes).hexdigest()
        ns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"
        rel="http://schemas.openxmlformats.org/officeDocument/2006/relationships"
        pkg="http://schemas.openxmlformats.org/package/2006/relationships"
        for i,(ref,status) in enumerate((("A1:AA2","matched"),("A1:BA2","different"),("XFD1:XFE2","invalid"),(None,"missing"))):
            sheet=work/f"filter-{i}.xlsx"
            with ZipFile(sheet,"w") as z:
                z.writestr("xl/workbook.xml",f'<workbook xmlns="{ns}" xmlns:r="{rel}"><sheets><sheet name="Report" r:id="r1"/></sheets></workbook>')
                z.writestr("xl/_rels/workbook.xml.rels",f'<Relationships xmlns="{pkg}"><Relationship Id="r1" Type="{rel}/worksheet" Target="worksheets/sheet1.xml"/></Relationships>')
                node=f'<autoFilter ref="{ref}"/>' if ref else ""
                z.writestr("xl/worksheets/sheet1.xml",f'<worksheet xmlns="{ns}">{node}</worksheet>')
            before=sheet.read_bytes()
            args=[command,"--verify-xlsx-filter-bounds",str(sheet),str(sheet_plan),"--require-plan-sha256",sheet_pin]
            trial=subprocess.run(args,cwd=work,capture_output=True,text=True)
            if (trial.returncode!=int(status!="matched") or json.loads(trial.stdout)["range_status"]!=status
                    or sheet.read_bytes()!=before or sheet_plan.read_bytes()!=sheet_bytes):
                raise RuntimeError("installed XLSX boundary receipt mismatch")
        stale=subprocess.run(args[:-1]+["0"*64],cwd=work,capture_output=True)
        if stale.returncode!=2 or stale.stdout:raise RuntimeError("installed XLSX stale approval accepted")
        print("Installed CLI: XLSX filter bounds and exact source plan checked.")

        chart_ns="http://schemas.openxmlformats.org/drawingml/2006/chart"
        chart_file=work/"chart.pptx"
        for axis_id,status in (("10",0),("-10",1)):
            with ZipFile(chart_file,"w") as z:
                z.writestr("ppt/charts/chart1.xml",f'<c:chartSpace xmlns:c="{chart_ns}"><c:chart><c:plotArea><c:barChart><c:axId val="{axis_id}"/><c:axId val="20"/></c:barChart><c:catAx><c:axId val="{axis_id}"/><c:crossAx val="20"/></c:catAx><c:valAx><c:axId val="20"/><c:crossAx val="{axis_id}"/></c:valAx></c:plotArea></c:chart></c:chartSpace>')
            raw=chart_file.read_bytes()
            trial=subprocess.run([command,"--verify-pptx-chart-axes",str(chart_file),"--part","ppt/charts/chart1.xml","--require-sha256",hashlib.sha256(raw).hexdigest()],cwd=work,capture_output=True,text=True)
            if trial.returncode!=status or json.loads(trial.stdout)["matches"]!=(status==0) or chart_file.read_bytes()!=raw:
                raise RuntimeError("installed PPTX chart axis receipt mismatch")
        print("Installed CLI: PPTX chart axis ID and reference graph checks passed.")
        pns="http://schemas.openxmlformats.org/presentationml/2006/main"
        for axis_id,status in (("10",0),("-10",1)):
            with ZipFile(chart_file,"w") as z:
                z.writestr("ppt/presentation.xml",f'<p:presentation xmlns:p="{pns}" xmlns:r="{rel}"><p:sldIdLst><p:sldId id="256" r:id="r1"/></p:sldIdLst></p:presentation>')
                z.writestr("ppt/_rels/presentation.xml.rels",f'<Relationships xmlns="{pkg}"><Relationship Id="r1" Type="{rel}/slide" Target="slides/slide1.xml"/></Relationships>')
                z.writestr("ppt/slides/slide1.xml",f'<p:sld xmlns:p="{pns}" xmlns:c="{chart_ns}" xmlns:r="{rel}"><c:chart r:id="r2"/></p:sld>')
                z.writestr("ppt/slides/_rels/slide1.xml.rels",f'<Relationships xmlns="{pkg}"><Relationship Id="r2" Type="{rel}/chart" Target="../charts/chart1.xml"/></Relationships>')
                z.writestr("ppt/charts/chart1.xml",f'<c:chartSpace xmlns:c="{chart_ns}"><c:chart><c:plotArea><c:barChart><c:axId val="{axis_id}"/><c:axId val="20"/></c:barChart><c:catAx><c:axId val="{axis_id}"/><c:crossAx val="20"/></c:catAx><c:valAx><c:axId val="20"/><c:crossAx val="{axis_id}"/></c:valAx></c:plotArea></c:chart></c:chartSpace>')
            raw=chart_file.read_bytes()
            trial=subprocess.run([command,"--verify-pptx-chart-roster",str(chart_file),"--require-sha256",hashlib.sha256(raw).hexdigest()],cwd=work,capture_output=True,text=True)
            if trial.returncode!=status or json.loads(trial.stdout)["matches"]!=(status==0) or chart_file.read_bytes()!=raw:
                raise RuntimeError("installed PPTX chart roster receipt mismatch")
        print("Installed CLI: PPTX directly attached chart roster checks passed.")

        for name in ("example.json", "fixture.py"):
            shutil.copyfile(SOURCE / name, work / name)
        compiler = shutil.which("batchreceipt-contract")
        if not compiler:
            raise RuntimeError("installed contract compiler missing")
        (work / "plan.csv").write_text(
            "input_id,path,kind\na,a.json,json\nb,b.json,json\n", encoding="utf-8"
        )
        subprocess.run([compiler, "plan.csv", "--out", "compiled.json"],
                       cwd=work, capture_output=True, text=True, check=True)
        compiled = json.loads((work / "compiled.json").read_text(encoding="utf-8"))
        if [item["id"] for item in compiled["inputs"]] != ["a", "b"]:
            raise RuntimeError("compiled input IDs differ")
        before = {p.name for p in work.iterdir()}
        validated = subprocess.run([command, "--validate-contract", "compiled.json"],
                                   cwd=work, capture_output=True, text=True, check=True)
        plan_summary = json.loads(validated.stdout)
        if (plan_summary.get("contract_valid") is not True or plan_summary["inputs"] != 2
                or plan_summary["artifacts"] != 2 or "ok" in plan_summary
                or {p.name for p in work.iterdir()} != before):
            raise RuntimeError("installed contract preflight failed or wrote files")
        print("Installed CLI: read-only contract preflight verified.")
        for contract, stage, checked in (("example.json", "out", True),
                                         ("compiled.json", "csv-out", False)):
            result = subprocess.run(
                [command, "--contract", contract, "--stage", stage, "--",
                 sys.executable, "fixture.py", "{out}", "partial"],
                cwd=work, capture_output=True, text=True,
            )
            receipt = json.loads(result.stdout)
            if (result.returncode != 1 or receipt["producer_exit"] != 0
                    or receipt["retry_candidates"] != ["b"]
                    or not (work / stage / "a.json").is_file()
                    or (work / stage / "b.json").exists()
                    or receipt["inputs"][0]["artifacts"][0]["identity_checked"] != checked):
                raise RuntimeError(f"unexpected installed CLI result: {result.returncode}, {receipt}")
        print("Installed CLI: original and CSV-compiled contracts detect partial delivery.")
        with (work / "extended.csv").open("w", encoding="utf-8", newline="") as stream:
            csv.writer(stream).writerows([
                ["input_id", "path", "kind", "identity_key", "expected_rows", "columns_json"],
                ["001", "a.json", "json", "id", "", ""],
                ["002", "b.csv", "csv", "", "2", '["id"]'],
            ])
        subprocess.run([compiler, "extended.csv", "--out", "extended.json"],
                       cwd=work, capture_output=True, text=True, check=True)
        producer = ("from pathlib import Path;import sys;p=Path(sys.argv[1]);"
                    "(p/'a.json').write_text('{\"id\":\"bad\"}');"
                    "(p/'b.csv').write_text('id\\n1\\n')")
        extended_pin = hashlib.sha256((work / "extended.json").read_bytes()).hexdigest()
        checked = subprocess.run([command, "--contract", "extended.json", "--require-contract-sha256", extended_pin,
                                  "--stage", "extended-out",
                                  "--exact-stage", "--", sys.executable, "-c", producer, "{out}"],
                                 cwd=work, capture_output=True, text=True)
        extended = json.loads(checked.stdout)
        if (checked.returncode != 1 or extended["producer_exit"] != 0
                or extended["retry_candidates"] != ["001", "002"]
                or [r["artifacts"][0]["status"] for r in extended["inputs"]]
                != ["wrong_identity", "wrong_row_count"]):
            raise RuntimeError("installed extended CSV plan acceptance failed")
        print("Installed CLI: extended CSV plan detects wrong identity and row count.")
        (work / "extended-receipt.json").write_text(checked.stdout, encoding="utf-8")
        selection = subprocess.run([command, "--select-retry-contract", "--contract", "extended.json",
                                    "--receipt", "extended-receipt.json", "--require-contract-sha256",
                                    extended_pin, "--out", "selected.json"],
                                   cwd=work, capture_output=True, text=True, check=True)
        selected = json.loads(selection.stdout)
        if (selected["selected_input_ids"] != ["001", "002"] or selected["producer_executed"]
                or selected["retry_authorized"]):
            raise RuntimeError("installed candidate selection failed")
        print("Installed CLI: candidate-input contract selection verified without execution.")
        recovered = work / "recovered"
        recovered.mkdir()
        (recovered / "a.json").write_text('{"id":"001"}', encoding="utf-8")
        (recovered / "b.csv").write_text("id\n1\n2\n", encoding="utf-8")
        check = subprocess.run([command, "--verify-recovery", "--contract", "extended.json",
                                "--receipt", "extended-receipt.json", "--require-contract-sha256",
                                extended_pin, "--original-stage", "extended-out", "--recovered-stage",
                                "recovered", "--include-byte-roster"], cwd=work, capture_output=True, text=True, check=True)
        combined = json.loads(check.stdout)
        if (combined["producer_executed"] or not combined["artifacts_match"]
                or any(row["source_stage"] != "recovered" for row in combined["inputs"])):
            raise RuntimeError("installed logical recovery verification failed")
        roster = combined["selected_byte_roster"]
        expected = [{"input_id": ident, "source_stage": "recovered", "path": path,
                     "size": len((recovered / path).read_bytes()),
                     "sha256": hashlib.sha256((recovered / path).read_bytes()).hexdigest()}
                    for ident, path in (("001", "a.json"), ("002", "b.csv"))]
        if roster != expected:
            raise RuntimeError("installed recovery byte roster differs from approved source")
        print("Installed CLI: disjoint-stage logical recovery and byte roster verified without merging.")



        producer = ("from pathlib import Path;import sys;p=Path(sys.argv[1]);"
                    "(p/'a.json').write_text('{}');(p/'b.json').write_text('{}');"
                    "(p/'extra.txt').touch()")
        exact = subprocess.run([command, "--contract", "compiled.json", "--stage", "extra",
                                "--exact-stage", "--", sys.executable, "-c", producer, "{out}"],
                               cwd=work, capture_output=True, text=True)
        report = json.loads(exact.stdout)
        if (exact.returncode != 1 or report["retry_candidates"] != []
                or report["stage_inventory"]["unexpected_files"] != ["extra.txt"]):
            raise RuntimeError("installed exact inventory failed")
        (work / "known.csv").write_text(
            "input_id,path,kind,expected_sha256\n"
            f"fixed,a.json,file,{hashlib.sha256(b'{}').hexdigest()}\n", encoding="utf-8")
        subprocess.run([compiler, "known.csv", "--out", "known.json"], cwd=work,
                       capture_output=True, text=True, check=True)
        plan_digest = hashlib.sha256((work / "known.json").read_bytes()).hexdigest()
        denied = subprocess.run([command, "--contract", "known.json",
                                 "--require-contract-sha256", "0"*64,
                                 "--stage", "wrong-plan", "--", sys.executable, "-c", "raise SystemExit(9)"],
                                cwd=work, capture_output=True, text=True)
        if denied.returncode != 2 or (work / "wrong-plan").exists():
            raise RuntimeError("installed contract pin did not refuse before stage")
        fixed_result = subprocess.run([command, "--contract", "known.json", "--stage", "known",
                                       "--require-contract-sha256", plan_digest,
                                       "--", sys.executable, "-c",
                                       "from pathlib import Path;import sys;Path(sys.argv[1],'a.json').write_bytes(b'[]')",
                                       "{out}"], cwd=work, capture_output=True, text=True)
        digest_receipt = json.loads(fixed_result.stdout)
        if (fixed_result.returncode != 1 or digest_receipt["retry_candidates"] != ["fixed"]
                or digest_receipt["contract_sha256"] != plan_digest
                or digest_receipt["inputs"][0]["artifacts"][0]["sha256_matches"] is not False):
            raise RuntimeError("installed known-byte identity check failed")
        print("Installed CLI: pinned contract refused mismatch; CSV-compiled artifact SHA-256 detected.")
        observed = subprocess.run([command, "--verify-stage", "--contract", "known.json",
                                   "--stage", "known", "--require-contract-sha256", plan_digest],
                                  cwd=work, capture_output=True, text=True)
        review = json.loads(observed.stdout)
        if (observed.returncode != 1 or review.get("artifacts_match") is not False
                or review.get("producer_executed") is not False
                or "producer_exit" in review or "ok" in review
                or review.get("contract_sha256") != plan_digest):
            raise RuntimeError("installed artifact-only recheck failed")
        print("Installed CLI: read-only stage verification does not claim producer success.")
        print(f"Installed CLI {declared_version}: version and exact inventory verified.")



if __name__ == "__main__":
    main()
