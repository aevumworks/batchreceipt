"""Local browser signature parity and byte-identical corrected-name download."""
import hashlib,json,os,re,tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from examples.image_share_format_receipt import batch

ROOT=Path(__file__).resolve().parent
DEMO=ROOT/"image-share-format-demo"
def replay():
    results=[];requests=[]
    with sync_playwright() as p:
        opts={"headless":True}
        if os.getenv("SHARE_CHROME_PATH"):opts["executable_path"]=os.environ["SHARE_CHROME_PATH"]
        browser=p.chromium.launch(**opts)
        context=browser.new_context(offline=True,accept_downloads=True,viewport={"width":390,"height":844})
        def blocked(route):
            requests.append(route.request.url);route.abort()
        context.route("http://**/*",blocked);context.route("https://**/*",blocked)
        page=context.new_page();page.goto((ROOT/"image-share-format-offline.html").as_uri())
        page.locator("#demo").click()
        expect(page.locator("#status")).to_have_text(re.compile(r"^Files: 3"))
        expected=batch([DEMO/n for n in ("preview.jpg","preview.webp","original.jpg")],decode=False)
        assert json.loads(page.locator("#receipt").text_content())==expected
        expect(page.locator("html")).to_have_js_property("scrollWidth",390)
        results.append({"case":"sample","matched_cli":True,"outcome":expected["outcome"]})
        with tempfile.TemporaryDirectory() as d:
            out=Path(d,"download.webp")
            with page.expect_download() as event:page.get_by_role("button",name="Save matching-suffix copy").click()
            download=event.value;download.save_as(out)
            assert download.suggested_filename=="preview.webp" and out.read_bytes()==(DEMO/"preview.jpg").read_bytes()
            results.append({"case":"download","filename":download.suggested_filename,"sha256":hashlib.sha256(out.read_bytes()).hexdigest(),"byte_identical":True})
            malformed=Path(d,"truncated.jpg");malformed.write_bytes(bytes.fromhex("89504e470d0a1a0a"))
            unknown=Path(d,"unknown.webp");unknown.write_bytes(b"not image")
            files=[malformed,unknown,DEMO/"original.jpg"]
            page.locator("#files").set_input_files(list(map(str,files)))
            expect(page.locator("#receipt")).to_have_text(re.compile(r'^\{'))
            expect(page.locator("#status")).to_have_text("Files: 3 · mismatches: 1 · unavailable: 1")
            expected=batch(files,decode=False)
            assert json.loads(page.locator("#receipt").text_content())==expected
            page.get_by_role("button",name="Save matching-suffix copy").click()
            expect(page.locator("#rows output")).to_have_text("Browser decode unavailable; no copy made.")
            assert malformed.read_bytes()==bytes.fromhex("89504e470d0a1a0a")
            results.append({"case":"truncated_and_unknown","matched_cli":True,"outcome":expected["outcome"],"decode_refused":True})
        assert not requests
        context.close();browser.close()
    return {"cases":results,"http_requests":len(requests),"viewport":[390,844]}
if __name__=="__main__":print(json.dumps(replay(),sort_keys=True,indent=2))
