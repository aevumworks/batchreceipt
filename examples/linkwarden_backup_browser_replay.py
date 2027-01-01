"""Actual local HTML browser/CLI parity, using only invented backups."""
import copy
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parent

def replay():
    demo=ROOT/"linkwarden-backup-demo/backup.json"
    fixture=json.loads(demo.read_bytes())
    simple={"collectionOrder":[],"pinnedLinks":[],"collections":[{"id":1,"links":[{"id":10,"url":"https://example.invalid/a","collectionOrder":1,"createdAt":"2024-01-01T00:00:00.000Z"}]}]}
    partial=copy.deepcopy(fixture);del partial["collectionOrder"]
    incomplete=copy.deepcopy(simple);del incomplete["pinnedLinks"]
    cases=[("pass",json.dumps(simple).encode(),False),("review",demo.read_bytes(),False),("partial",json.dumps(partial).encode(),False),("incomplete",json.dumps(incomplete).encode(),False),("wrong_pin",demo.read_bytes(),True),("malformed",b"{",False),("invalid_utf8",b"\xff",False)]
    rows=[];blocked=[]
    with sync_playwright() as p:
        options={"headless":True}
        if os.getenv("LINKWARDEN_CHROME_PATH"):options["executable_path"]=os.environ["LINKWARDEN_CHROME_PATH"]
        browser=p.chromium.launch(**options)
        context=browser.new_context(offline=True,viewport={"width":390,"height":844})
        def route(r):
            blocked.append(r.request.url);r.abort()
        context.route("http://**/*",route);context.route("https://**/*",route)
        page=context.new_page();page.goto((ROOT/"linkwarden-backup-offline.html").as_uri())
        page.locator("#demo").click()
        page.wait_for_function("document.getElementById('demo').disabled === false && document.getElementById('result').textContent.startsWith('{')")
        observed=json.loads(page.locator("#result").text_content());assert observed==json.loads((ROOT/"linkwarden-backup-demo/receipt.json").read_text())
        rows.append({"case":"demo","status":observed["status"],"known_mismatch":observed["known_mismatch"],"matches_cli":True})
        assert page.evaluate("document.documentElement.scrollWidth===window.innerWidth")
        with tempfile.TemporaryDirectory() as d:
            for name,raw,wrong in cases:
                pin="0"*64 if wrong else hashlib.sha256(raw).hexdigest()
                source=Path(d,"backup file.json");source.write_bytes(raw)
                cli=subprocess.run(["node",str(ROOT/"linkwarden_backup_receipt.mjs"),str(source),"--require-sha256",pin],capture_output=True,text=True)
                expected=json.loads(cli.stdout)
                page.locator("#backup").set_input_files(str(source));page.locator("#pin").fill(pin);page.locator("#run").click()
                page.wait_for_function("document.getElementById('run').disabled === false && document.getElementById('result').textContent.startsWith('{')")
                actual=json.loads(page.locator("#result").text_content())
                assert actual==expected,(name,actual,expected)
                assert source.read_bytes()==raw
                rows.append({"case":name,"status":actual["status"],"known_mismatch":actual.get("known_mismatch"),"matches_cli":True})
        assert not blocked
        context.close();browser.close()
    return {"cases":rows,"network_requests":len(blocked),"viewport":[390,844]}
if __name__=="__main__":print(json.dumps(replay(),sort_keys=True,indent=2))
