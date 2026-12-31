"""Verify independently approved same-document ID links in trusted static, balanced HTML."""
import argparse
import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
import re
from urllib.parse import unquote_to_bytes

MAX_BYTES=2*1024*1024
MAX_NODES=20000
VOID=set("area base br col embed hr img input link meta param source track wbr".split())

def plain(text):
    return " ".join(text.split())

def literal(s):
    if type(s) is not str or len(s)>4096 or "\0" in s:raise ValueError("bounded literal string required")
    return s

def fragment(href):
    # Narrow static profile: exact leading hash, nonempty UTF-8 ID.
    if not href.startswith("#") or len(href)==1 or re.search(r"%(?![0-9a-fA-F]{2})",href):raise ValueError("unsupported fragment")
    result=unquote_to_bytes(href[1:]).decode("utf8","strict")
    if ":~:" in result or not result:raise ValueError("text fragments outside profile")
    return literal(result)

class Document(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack=[];self.targets={};self.links=[];self.count=0
    def start(self,tag,attrs,closed):
        self.count+=1
        if self.count>MAX_NODES or len(self.stack)>128:raise ValueError("HTML budget")
        if tag in ("base","script","template"):raise ValueError("dynamic or base-relative HTML outside profile")
        a={}
        for k,v in attrs:
            if k in a:raise ValueError("duplicate attribute")
            a[k]=v
        node={"tag":tag,"text":[],"text_size":0,"id":a.get("id"),"href":a.get("href") if tag=="a" else None}
        if node["id"] is not None:literal(node["id"])
        href=node["href"]
        if href is not None and href.strip().startswith("#") and href!=href.strip():raise ValueError("ambiguous whitespace in fragment")
        if href is not None and href.startswith("#"):
            node["target"]=fragment(href);self.links.append(node)
        if node["id"] is not None:self.targets.setdefault(node["id"],[]).append(node)
        if not closed and tag not in VOID:self.stack.append(node)
    def handle_starttag(self,tag,attrs):self.start(tag,attrs,False)
    def handle_startendtag(self,tag,attrs):
        if tag not in VOID:raise ValueError("non-void self-closing markup outside scope")
        self.start(tag,attrs,True)
    def handle_endtag(self,tag):
        if not self.stack or self.stack[-1]["tag"]!=tag:raise ValueError("balanced HTML required")
        self.stack.pop()
    def handle_data(self,data):
        for node in self.stack:
            if node["id"] is not None or "target" in node:
                node["text_size"]+=len(data)
                if node["text_size"]>4096:raise ValueError("target/link text budget")
                node["text"].append(data)
    def capture(self):
        if self.stack:raise ValueError("unclosed element")
        rows=[];cache={};body_budget=0
        for node in self.links:
            target=node["target"];found=self.targets.get(target,[])
            if target not in cache:cache[target]=plain("".join(found[0]["text"])) if len(found)==1 else None
            label=plain("".join(node["text"]));target_text=cache[target]
            body_budget+=len(label)+len(target)+len(target_text or "")
            if body_budget>MAX_BYTES:raise ValueError("observation text budget")
            rows.append({"label":label,"target":target,"target_count":len(found),"target_text":target_text})
        return rows

def observe(text):
    parser=Document();parser.feed(text);parser.close();return parser.capture()

def review(plan,actual):
    if type(plan) is not list or len(plan)>MAX_NODES:raise ValueError("approved ordered link list required")
    wanted=[]
    for row in plan:
        if type(row) is not dict or set(row)!={"label","target","target_text"}:raise ValueError("explicit link contract required")
        label,target,target_text=(literal(row[k]) for k in ("label","target","target_text"))
        if not target:raise ValueError("nonempty target required")
        wanted.append({"label":plain(label),"target":target,"target_text":plain(target_text),"target_count":1})
    changed=[]
    for i,(a,b) in enumerate(zip(wanted,actual)):
        fields=[k for k in a if a[k]!=b[k]]
        if fields:changed.append({"index":i,"fields":fields})
    return {"matched":wanted==actual,"approved_count":len(wanted),"observed_count":len(actual),"differences":changed,"observed":actual}

def read(path):
    with path.open("rb") as f:raw=f.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES:raise ValueError("file bound")
    return raw

def unique(pairs):
    d={}
    for k,v in pairs:
        if k in d:raise ValueError("duplicate plan field")
        d[k]=v
    return d

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("approved",type=Path);p.add_argument("html",type=Path);p.add_argument("--require-approved-sha256",required=True);a=p.parse_args(argv)
    try:
        raw=read(a.approved)
        if hashlib.sha256(raw).hexdigest()!=a.require_approved_sha256:raise ValueError("approval pin")
        result=review(json.loads(raw,object_pairs_hook=unique),observe(read(a.html).decode("utf8","strict")))
    except (OSError,ValueError,TypeError) as exc:
        print(json.dumps({"status":"unavailable","reason":type(exc).__name__}));return 2
    print(json.dumps(result,sort_keys=True,ensure_ascii=True));return 0 if result["matched"] else 1
if __name__=="__main__":raise SystemExit(main())
