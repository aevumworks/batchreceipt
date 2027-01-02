"""Local invented relation replay; informed by public Jellyfin source, not a live server."""
import argparse,hashlib,json,sqlite3,tempfile
from pathlib import Path
from examples.movie_extra_roster import review
PIN="03df015992ee4e95e175c499b36a7b21d9facc4f391cfd89235ad652d2eb0b11"
MODEL=[("a","a1","part"),("a","a2","part"),("a","a3","alternate"),("b","b1","part"),("b","b2","part")]
EXTRAS=[("a-extra1","a1","trailer"),("a-extra2","a2","bloopers"),("a-extra3","a3","alternate trailer"),("b-extra","b2","bloopers")]
APPROVAL=[{"movie":"a","expected_extras":["a-extra1","a-extra2","a-extra3"]},{"movie":"b","expected_extras":["b-extra"]},{"movie":"empty","expected_extras":[]}]

def run(source,out=None):
    raw=Path(source).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=PIN or b"return [Id, .. LibraryManager.GetLocalAlternateVersionIds(this)];" not in raw:
        raise ValueError("source pin or expression")
    records=[]
    with tempfile.TemporaryDirectory() as d:
        db=Path(d)/"library.sqlite";c=sqlite3.connect(db)
        c.execute("CREATE TABLE versions(movie TEXT,id TEXT PRIMARY KEY,kind TEXT)")
        c.execute("CREATE TABLE extras(id TEXT PRIMARY KEY,version TEXT,label TEXT)")
        c.executemany("INSERT INTO versions VALUES(?,?,?)",MODEL);c.executemany("INSERT INTO extras VALUES(?,?,?)",EXTRAS);c.commit()
        before=db.read_bytes()
        # This is deliberately a query model, not the full upstream refresh/owner mechanism.
        full=[{"movie":r["movie"],"visible_extras":[x[0] for x in c.execute("SELECT e.id FROM extras e JOIN versions v ON e.version=v.id WHERE v.movie=? ORDER BY e.id",(r["movie"],))]} for r in APPROVAL]
        primary_alternate=[{"movie":r["movie"],"visible_extras":[x[0] for x in c.execute("SELECT e.id FROM extras e JOIN versions v ON e.version=v.id WHERE v.movie=? AND (v.kind='alternate' OR v.id IN ('a1','b1')) ORDER BY e.id",(r["movie"],))]} for r in APPROVAL]
        c.close();assert before==db.read_bytes()
        variants={"all_parts":full,"primary_and_alternates":primary_alternate,
                  "cross_movie":[{"movie":"a","visible_extras":["a-extra1","a-extra2","b-extra"]},{"movie":"b","visible_extras":["a-extra3"]},full[2]],
                  "missing_empty_movie":full[:-1],"reordered":list(reversed(full))}
        for kind,rows in variants.items():
            r=review(APPROVAL,rows)
            if r["matched"]!=(kind in ("all_parts","reordered")):raise ValueError("unexpected verdict")
            records.append({"fixture":kind,**r})
        if out:
            out.mkdir(parents=True,exist_ok=True)
            for name,obj in (("approved",APPROVAL),("all-parts",full),("primary-and-alternate",primary_alternate)):
                (out/(name+".json")).write_text(json.dumps(obj,indent=2,sort_keys=True)+"\n")
    return {"source_sha256":PIN,"records":records,"actual_server_run":False,"files_unchanged":True}
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("source");p.add_argument("--example-dir",type=Path);a=p.parse_args()
    print(json.dumps(run(a.source,a.example_dir),indent=2,sort_keys=True))
