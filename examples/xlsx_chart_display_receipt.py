"""Compare an attached chart's literal visible-only and blank-display declarations."""
import argparse,hashlib,json,re,tempfile
from pathlib import Path
import xml.etree.ElementTree as ET
from zipfile import ZipFile,BadZipFile
from examples.xlsx_merge_receipt import selected_worksheet,S,R,tag,xml
from examples.xlsx_chart_binding_receipt import C,X,relationship,read as binding
from examples.xlsx_chart_cache_receipt import snapshot

def policy(chart):
    def value(name,allowed,implicit=None):
        nodes=chart.findall(tag(C,name))
        if not nodes:return None
        if len(nodes)!=1 or list(nodes[0]) or set(nodes[0].attrib)-{'val'}:raise ValueError('ambiguous chart declaration')
        v=nodes[0].get('val',implicit)
        if v not in allowed:raise ValueError('unsupported chart value')
        return allowed[v]
    return {'plot_visible_only':value('plotVisOnly',{'1':True,'true':True,'0':False,'false':False},'true'),
            'display_blanks_as':value('dispBlanksAs',{'gap':'gap','zero':'zero','span':'span'})}

def inspect(path,sheet):
    refs=binding(path,sheet)
    if refs is None:return None
    page,part=selected_worksheet(Path(path),sheet,with_part=True)
    drawings=page.findall(tag(S,'drawing'))
    if len(drawings)!=1:raise ValueError('ambiguous drawing')
    with ZipFile(path) as z:
        drawing=relationship(z,part,drawings[0].get(tag(R,'id')),'drawing','drawings')
        root=xml(z,drawing)
        if root.tag!=tag(X,'wsDr'):raise ValueError('unsupported drawing')
        charts=root.findall('.//'+tag(C,'chart'))
        if len(charts)!=1:raise ValueError('only one attached chart')
        chart=xml(z,relationship(z,drawing,charts[0].get(tag(R,'id')),'chart','charts'))
        nodes=chart.findall(tag(C,'chart'))
        if chart.tag!=tag(C,'chartSpace') or len(nodes)!=1:raise ValueError('unsupported chart scope')
        return {'binding':refs,'policy':policy(nodes[0])}

def compare(approved,received,sheet,pin):
    if not isinstance(pin,str) or not re.fullmatch(r'[a-f0-9]{64}',pin):raise ValueError('approval digest required')
    with tempfile.TemporaryDirectory(prefix='chart-display-') as td:
        a=Path(td)/'a.xlsx';b=Path(td)/'b.xlsx'
        if snapshot(approved,a)!=pin:raise ValueError('approved snapshot digest mismatch')
        digest=snapshot(received,b);r=compare_snapshots(a,b,sheet)
    return {**r,'approved_sha256':pin,'observed_sha256':digest}

def compare_snapshots(a,b,sheet):
    x,y=inspect(a,sheet),inspect(b,sheet)
    if x is None:raise ValueError('approved chart unavailable')
    changes=['missing_chart'] if y is None else [k for k in x['policy'] if x['policy'][k]!=y['policy'][k]]
    binding_equal=y is not None and x['binding']==y['binding']
    return {'matches':not changes and binding_equal,'binding_equal':binding_equal,'changed':changes,
            'approved_policy':x['policy'],'observed_policy':y['policy'] if y is not None else None,
            'scope':'selected_attached_chart_literal_display_declarations_not_rendering'}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('approved',type=Path);p.add_argument('received',type=Path);p.add_argument('--sheet',required=True);p.add_argument('--require-approved-sha256',required=True);a=p.parse_args()
    try:r=compare(a.approved,a.received,a.sheet,a.require_approved_sha256)
    except (OSError,ValueError,KeyError,TypeError,RuntimeError,BadZipFile,ET.ParseError):p.exit(2,'chart display evidence unavailable\n')
    print(json.dumps(r,sort_keys=True));return int(not r['matches'])
if __name__=='__main__':raise SystemExit(main())
