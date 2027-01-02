"""Read-only receipt for an explicitly approved simple MWG face list."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
from xml.etree import ElementTree as ET

RDF="{http://www.w3.org/1999/02/22-rdf-syntax-ns#}"
MWG="{http://www.metadataworkinggroup.com/schemas/regions/}"
LIMIT=1024*1024

def read(path):
    with Path(path).open("rb") as stream:
        data=stream.read(LIMIT+1)
    if len(data)>LIMIT:
        raise ValueError("size limit")
    return data

def extract(data):
    text=data.decode("utf-8-sig")
    if "<!" in text:
        raise ValueError("unsupported XML declaration")
    root=ET.fromstring(text)
    regions=list(root.iter(MWG+"Regions"))
    all_lists=list(root.iter(MWG+"RegionList"))
    if any(any(key in node.attrib for key in (MWG+"Regions",MWG+"RegionList")) for node in root.iter()):
        raise ValueError("unsupported region attributes")
    if not regions:
        if all_lists:
            raise ValueError("unsupported region structure")
        return {"state":"absent","names":[]}
    if len(regions)!=1 or len(all_lists)!=1:
        raise ValueError("ambiguous or unsupported region list")
    region=regions[0]
    if not any(region in parent.findall(MWG+"Regions") for parent in root.iter(RDF+"Description")):
        raise ValueError("unsupported region position")
    containers=[region]+list(region.findall(RDF+"Description"))
    lists=[node for parent in containers for node in parent.findall(MWG+"RegionList")]
    if lists!=all_lists:
        raise ValueError("unsupported nested region list")
    node=lists[0]
    if len(node)!=1 or node[0].tag not in (RDF+"Bag",RDF+"Seq"):
        raise ValueError("unsupported collection")
    if node.attrib or node[0].attrib or (node.text or "").strip() or (node[0].text or "").strip():
        raise ValueError("unsupported collection data")
    names=[]
    for item in node[0]:
        if item.tag!=RDF+"li":
            raise ValueError("unsupported item")
        def field(name):
            key=MWG+name
            values=[item.attrib[key]] if key in item.attrib else []
            children=item.findall(key)
            if any(len(x) or x.attrib for x in children):
                raise ValueError("unsupported region field")
            values += [x.text or "" for x in children]
            if len(values)!=1:
                raise ValueError("missing or ambiguous region field")
            return values[0]
        if field("Type")!="Face":
            raise ValueError("only Face regions are supported")
        name=field("Name")
        if not name:
            raise ValueError("unnamed region")
        names.append(name)
    return {"state":"present","names":sorted(names)}

def unique(pairs):
    result={}
    for key,value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key]=value
    return result

def main(args=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("sidecar",type=Path)
    p.add_argument("plan",type=Path)
    p.add_argument("--require-plan-sha256",required=True)
    a=p.parse_args(args)
    try:
        raw=read(a.plan)
        if hashlib.sha256(raw).hexdigest()!=a.require_plan_sha256:
            raise ValueError("plan digest")
        plan=json.loads(raw,object_pairs_hook=unique)
        if not isinstance(plan,dict) or set(plan)!={"state","names"} or plan["state"] not in ("present","absent") or not isinstance(plan["names"],list) or any(not isinstance(n,str) or not n for n in plan["names"]) or (plan["state"]=="absent" and plan["names"]):
            raise ValueError("invalid plan")
        raw=read(a.sidecar)
        actual=extract(raw)
        match=actual=={"state":plan["state"],"names":sorted(plan["names"])}
        print(json.dumps({"actual":actual,"match":match,"sha256":hashlib.sha256(raw).hexdigest()},ensure_ascii=True))
        return 0 if match else 1
    except (OSError, ValueError, ET.ParseError) as exc:
        print(json.dumps({"error":str(exc)}))
        return 2

if __name__=="__main__":
    sys.exit(main())
