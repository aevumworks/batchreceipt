"""Native HTML -> Markdown -> Pandoc JSON plain-list round-trip study."""
import argparse
import hashlib
import json
import subprocess
from examples.pandoc_list_tree_receipt import project,review

STYLES={"1":"Decimal","a":"LowerAlpha","A":"UpperAlpha","i":"LowerRoman","I":"UpperRoman"}
def text(s):return {"kind":"text","text":s}
def ordered(n,style,items):return {"kind":"ordered","start":n,"style":style,"items":items}

def run(binary):
    def command(src,old,new):
        return subprocess.run([binary,"-f",old,"-t",new],input=src.encode(),capture_output=True,timeout=10,check=True).stdout.decode()
    version=subprocess.run([binary,"--version"],capture_output=True,text=True,check=True,timeout=10).stdout.splitlines()[0]
    rows=[]
    for typ,style in STYLES.items():
        for start in (1,2,3,5):
            html=(f'<ol><li>First<ol type="{typ}"><li>alpha</li><li>beta</li></ol></li>'
                  f'<li>Next<ol type="{typ}" start="{start}"><li>gamma</li></ol></li></ol>')
            expected=[ordered(1,"Decimal",[[text("First"),ordered(1,style,[[text("alpha")],[text("beta")]])],
                                              [text("Next"),ordered(start,style,[[text("gamma")]])]])]
            source=json.loads(command(html,"html","json"))
            assert project(source)==expected,(typ,start,project(source))
            md=command(html,"html","markdown")
            candidate=json.loads(command(md,"markdown","json"))
            r=review(source,candidate)
            rows.append(dict(style=style,start=start,markdown=md,tree=project(candidate),**r))
    return {"pandoc":version,"rows":rows}

def summary(r):
    return {"pandoc":r["pandoc"],"cases":len(r["rows"]),"matches":sum(x["match"] for x in r["rows"]),
            "rows_sha256":hashlib.sha256(json.dumps(r["rows"],ensure_ascii=False,sort_keys=True,separators=(",",":")).encode()).hexdigest()}
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("binary");p.add_argument("--summary",action="store_true");a=p.parse_args()
    r=run(a.binary);print(json.dumps(summary(r) if a.summary else r,sort_keys=True,ensure_ascii=False,indent=2))
