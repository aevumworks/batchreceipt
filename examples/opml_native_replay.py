"""Actual listparser 0.20 projection; re-export is a deliberately minimal adapter."""
import hashlib
import json
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as E
from pathlib import Path
import importlib.metadata
import listparser

from examples.test_opml_subscription_receipt import feed, folder, opml

SCRIPT = Path(__file__).with_name("opml_subscription_receipt.py")
backend = "lxml" if listparser.lxml is not None else "stdlib"
rows=[]
with tempfile.TemporaryDirectory() as temp:
    d=Path(temp)
    for p in ("frss","alternate"):
        for ttl in (None,60,-60,3600,-3600,86400):
            for priority in (None,"hidden"):
                attrs=" ".join(x for x in [
                    f'{p}:ttl="{ttl}"' if ttl is not None else "",
                    f'{p}:priority="{priority}"' if priority is not None else "",
                ] if x)
                for encoding,prefix_bytes,label in (("declared",b'<?xml version="1.0" encoding="UTF-8"?>',"中文"),("bom",b"\xef\xbb\xbf","中文"),("unmarked",b"","中文"),("unmarked",b"","ASCII")):
                    source=prefix_bytes+opml(folder("Research",folder(label,feed(attrs=attrs))),p)
                    parsed=listparser.parse(source)
                    assert not parsed.bozo and len(parsed.feeds)==1
                    entry=parsed.feeds[0]
                    assert entry.title=="Example" and entry.url=="https://example.invalid/feed"
                    expected_label=label if backend=="stdlib" or encoding!="unmarked" or label=="ASCII" else label.encode("utf-8").decode("latin-1")
                    assert entry.categories==[["Research",expected_label]],entry.categories
                    assert "ttl" not in entry and "priority" not in entry
                    # Ordinary portable feed-list re-export from documented parser output.
                    root=E.Element("opml",version="2.0")
                    body=E.SubElement(root,"body")
                    n=body
                    for folder_label in entry.categories[0]:
                        n=E.SubElement(n,"outline",text=folder_label)
                    E.SubElement(n,"outline",text=entry.title,xmlUrl=entry.url,type="rss")
                    projected=E.tostring(root,encoding="utf-8")
                    for mode,candidate in (("listparser_projection",projected),("xml_roundtrip",E.tostring(E.fromstring(source),encoding="utf-8"))):
                        ref=d/"reference.opml"; out=d/"candidate.opml"
                        ref.write_bytes(source);out.write_bytes(candidate)
                        q=subprocess.run([sys.executable,"-B",str(SCRIPT),str(ref),str(out),"--expected-sha256",hashlib.sha256(source).hexdigest()],check=False,capture_output=True)
                        result=json.loads(q.stdout)
                        expected=mode=="listparser_projection" and (ttl is not None or priority is not None or expected_label!=label)
                        assert q.returncode==int(expected),(encoding,label,ttl,priority,mode,expected_label,source,candidate,result)
                        assert result["source_subscriptions"]==result["candidate_subscriptions"]==1
                        assert ref.read_bytes()==source and out.read_bytes()==candidate
                        rows.append({"encoding":encoding,"label":label,"parser_category":entry.categories[0][1],"prefix":p,"ttl":ttl,"priority":priority,"mode":mode,"receipt":result,"exit":q.returncode})
full=json.dumps({"listparser":importlib.metadata.version("listparser"),"records":rows},sort_keys=True,separators=(",",":"))+"\n"
groups=[]
for key in sorted({(r["encoding"],r["label"],r["mode"]) for r in rows}):
    group=[r for r in rows if (r["encoding"],r["label"],r["mode"])==key]
    groups.append({"encoding":key[0],"label":key[1],"mode":key[2],"cases":len(group),
                   "mismatches":sum(r["exit"] for r in group),
                   "missing_memberships":sum(r["receipt"]["missing_memberships"] for r in group)})
print(json.dumps({"listparser":importlib.metadata.version("listparser"),"backend":backend,"cli_cases":len(rows),
                  "mismatches":sum(r["exit"] for r in rows),"full_records_sha256":hashlib.sha256(full.encode()).hexdigest(),"groups":groups},sort_keys=True,separators=(",",":")))
