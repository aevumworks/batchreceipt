"""Check one explicit direct DXF INSERT of a single planar LINE in modelspace coordinates."""
import argparse
import json
import math
from pathlib import Path


def inspect(path,handle,expected_units,start,end,tolerance):
    import ezdxf
    if not path.is_file() or path.stat().st_size>32*1024*1024:
        raise ValueError('expected a trusted small DXF')
    if (expected_units not in (1,2,4,5,6) or not math.isfinite(tolerance) or tolerance<0
            or not all(math.isfinite(x) for x in (*start,*end))):
        raise ValueError('declare supported units code, finite endpoints and nonnegative tolerance')
    doc=ezdxf.readfile(path)
    if doc.units!=expected_units:raise ValueError('declared drawing units differ or are unavailable')
    matches=[e for e in doc.modelspace() if e.dxf.handle==handle.upper()]
    if len(matches)!=1 or matches[0].dxftype()!='INSERT':
        raise ValueError('selected direct modelspace INSERT required')
    insert=matches[0]
    if (insert.dxf.row_count!=1 or insert.dxf.column_count!=1 or tuple(insert.dxf.extrusion)!=(0,0,1)
            or insert.dxf.insert.z!=0 or insert.attribs
            or not all(math.isfinite(x) for x in (insert.dxf.xscale,insert.dxf.yscale,insert.dxf.zscale,insert.dxf.rotation))
            or min(insert.dxf.xscale,insert.dxf.yscale,insert.dxf.zscale)<=0):
        raise ValueError('unsupported insert placement or array')
    block=doc.blocks.get(insert.dxf.name)
    if block is None or block.block.dxf.flags & (4|8|16|32|64) or block.block.dxf.base_point.z!=0:
        raise ValueError('external or nonplanar block unsupported')
    members=list(block)
    if len(members)!=1 or members[0].dxftype()!='LINE':
        raise ValueError('requires one direct block LINE with no nested members')
    member=members[0]
    if member.dxf.start.z!=0 or member.dxf.end.z!=0:
        raise ValueError('nonplanar source line unsupported')
    placed=list(insert.virtual_entities())
    if len(placed)!=1 or placed[0].dxftype()!='LINE':raise ValueError('virtual line unavailable')
    p,q=placed[0].dxf.start,placed[0].dxf.end
    if p.z!=0 or q.z!=0 or not all(math.isfinite(x) for x in (*p,*q)):
        raise ValueError('nonfinite or nonplanar transformed line unsupported')
    actual_start=(p.x,p.y);actual_end=(q.x,q.y)
    errors=[math.dist(actual_start,start),math.dist(actual_end,end)]
    return {'scope':'single_planar_insert_line_modelspace_coordinates','declared_units':doc.units,
            'start':actual_start,'end':actual_end,'endpoint_errors':errors,
            'matches':all(x<=tolerance for x in errors),'tolerance':tolerance}


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('dxf',type=Path)
    p.add_argument('--insert-handle',required=True);p.add_argument('--insunits',required=True,type=int)
    p.add_argument('--start',required=True,nargs=2,type=float);p.add_argument('--end',required=True,nargs=2,type=float)
    p.add_argument('--tolerance',required=True,type=float)
    args=p.parse_args(argv)
    try:
        from ezdxf import DXFError
    except ImportError:p.exit(2,'optional ezdxf unavailable\n')
    try:r=inspect(args.dxf,args.insert_handle,args.insunits,args.start,args.end,args.tolerance)
    except (OSError,ValueError,TypeError,KeyError,DXFError,OverflowError) as e:
        p.exit(2,f'review unavailable: {type(e).__name__}\n')
    print(json.dumps(r,sort_keys=True));return int(not r['matches'])


if __name__=='__main__':raise SystemExit(main())
