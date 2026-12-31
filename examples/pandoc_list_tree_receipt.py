"""Read-only narrow Pandoc JSON list-tree and plain-text acceptance."""
import argparse
import hashlib
import json
from pathlib import Path

LIMIT=4*1024*1024
STYLES={"DefaultStyle":"Decimal","Decimal":"Decimal","LowerAlpha":"LowerAlpha","UpperAlpha":"UpperAlpha","LowerRoman":"LowerRoman","UpperRoman":"UpperRoman"}
def project(doc):
    if type(doc) is not dict or type(doc.get("blocks")) is not list:
        raise ValueError("Pandoc JSON document required")
    budget=0
    def visit(blocks,depth):
        nonlocal budget
        if type(blocks) is not list or depth>32:raise ValueError("bounded block tree")
        result=[]
        for block in blocks:
            budget+=1
            if budget>20000 or type(block) is not dict or set(block)!={"t","c"}:raise ValueError("unsupported block")
            kind,content=block["t"],block["c"]
            if kind in ("Plain","Para"):
                if type(content) is not list:raise ValueError("plain inline roster required")
                parts=[]
                for token in content:
                    budget+=1
                    if budget>20000 or type(token) is not dict:raise ValueError("inline budget")
                    if token.get("t")=="Str" and type(token.get("c")) is str:parts.append(token["c"])
                    elif token.get("t") in ("Space","SoftBreak","LineBreak") and set(token)=={"t"}:parts.append(" ")
                    else:raise ValueError("only plain text inlines supported")
                result.append({"kind":"text","text":"".join(parts)})
            elif kind in ("OrderedList","BulletList"):
                if kind=="OrderedList":
                    if type(content) is not list or len(content)!=2 or type(content[0]) is not list or len(content[0])!=3:
                        raise ValueError("ordered list attributes required")
                    start,style,delimiter=content[0];items=content[1]
                    if type(start) is not int or not 1<=start<=10**6 or type(style) is not dict or style.get("t") not in STYLES:
                        raise ValueError("supported ordered list declaration required")
                    row={"kind":"ordered","start":start,"style":STYLES[style["t"]]}
                else:items=content;row={"kind":"bullet"}
                if type(items) is not list or not items:raise ValueError("nonempty list items required")
                row["items"]=[visit(item,depth+1) for item in items];result.append(row)
            else:raise ValueError("unsupported block in plain-list profile")
        return result
    return visit(doc["blocks"],0)

def review(source,observed):
    a=project(source);b=project(observed)
    def counts(blocks):
        lists=items=0
        for block in blocks:
            if block["kind"]!="text":
                lists+=1;items+=len(block["items"])
                for i in block["items"]:
                    c=counts(i);lists+=c["lists"];items+=c["items"]
        return {"lists":lists,"items":items}
    return {"match":a==b,"expected":counts(a),"observed":counts(b)}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("approved",type=Path);p.add_argument("observed",type=Path);p.add_argument("--approved-sha256",required=True);a=p.parse_args()
    def load(path):
        with path.open("rb") as f:raw=f.read(LIMIT+1)
        if len(raw)>LIMIT:raise ValueError("evidence byte budget")
        return raw
    def unique(pairs):
        out={}
        for k,v in pairs:
            if k in out:raise ValueError("duplicate JSON key")
            out[k]=v
        return out
    try:
        raw=load(a.approved)
        if hashlib.sha256(raw).hexdigest()!=a.approved_sha256:raise ValueError("approved pin")
        result=review(json.loads(raw,object_pairs_hook=unique),json.loads(load(a.observed),object_pairs_hook=unique))
    except (ValueError,TypeError,OSError,RecursionError):p.exit(2,"list-tree evidence unavailable\n")
    print(json.dumps(result,sort_keys=True));return int(not result["match"])
if __name__=="__main__":raise SystemExit(main())
