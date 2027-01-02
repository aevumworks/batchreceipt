"""SQLite projection of the pinned public mobile city-grouping expression."""
import argparse,hashlib,json,sqlite3,tempfile
from pathlib import Path
from examples.place_roster_receipt import review

PIN="db73c9010d88e005c801d7d3296cecac6cf9113a3ebcef06bc9dcb2363647a4c"
ROWS=[
    {"id":"a1","country":"Example A","state":"North","city":"Springfield"},
    {"id":"a2","country":"Example A","state":"North","city":"Springfield"},
    {"id":"a3","country":"Example A","state":"South","city":"Springfield"},
    {"id":"a4","country":"Example B","state":"North","city":"Springfield"},
    {"id":"a5","country":"Example A","state":"North","city":"星城"},
    {"id":"a6","country":"Example A","state":"South","city":"星城"},
    {"id":"a7","country":"Example A","state":None,"city":"Springfield"},
    {"id":"a8","country":"Example B","state":"West","city":None},
    {"id":"a9","country":"Example B","state":"West","city":"星城"},
]
def run(source,out=None):
    raw=Path(source).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=PIN:raise ValueError("pin")
    body=raw.decode().split("Future<List<(String, String)>> getPlaces(String userId)",1)[1].split("Future<void> trash(",1)[0]
    if "..groupBy([_db.remoteExifEntity.city])" not in body:raise ValueError("grouping changed")
    records=[]
    # Match the projected city-only GROUP BY; this is not a full Drift/Dart app run.
    with tempfile.TemporaryDirectory() as tmp:
        for size,rows in [("distinct_names",[ROWS[0],ROWS[4]]),("same_country_states",[ROWS[0],ROWS[1],ROWS[2]]),("all",ROWS)]:
            for order in ("normal","reversed"):
                db=Path(tmp)/(size+"-"+order+".sqlite")
                c=sqlite3.connect(db)
                c.execute("CREATE TABLE places (id TEXT PRIMARY KEY,country TEXT,state TEXT,city TEXT)")
                c.executemany("INSERT INTO places VALUES(:id,:country,:state,:city)",rows if order=="normal" else list(reversed(rows)));c.commit()
                before=db.read_bytes()
                projected=[r[0] for r in c.execute("SELECT id,city FROM places WHERE city IS NOT NULL GROUP BY city ORDER BY city")]
                # Explicit complete tuple, with stable representative.
                fixed=[r[0] for r in c.execute("SELECT min(id) FROM places WHERE country IS NOT NULL AND state IS NOT NULL AND city IS NOT NULL AND trim(country)!='' AND trim(state)!='' AND trim(city)!='' GROUP BY country,state,city ORDER BY country,state,city")]
                c.close()
                assert db.read_bytes()==before
                a,b=review(rows,projected),review(rows,fixed)
                assert b["matched"]
                records.append({"fixture":size,"order":order,"city_only":a,"complete_tuple":b})
                if out and size=="all" and order=="normal":
                    out.mkdir(parents=True,exist_ok=True)
                    for name,obj in (("approved",rows),("city-only",projected),("explicit-tuple",fixed)):
                        (out/(name+".json")).write_text(json.dumps(obj,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    return {"source_sha256":PIN,"records":records,"actual_app_run":False,"files_unchanged":True}
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("source");p.add_argument("--example-dir",type=Path);a=p.parse_args()
    print(json.dumps(run(a.source,a.example_dir),sort_keys=True,indent=2,ensure_ascii=False))
