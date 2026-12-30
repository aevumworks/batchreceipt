"""Actual XlsxWriter display policy and openpyxl reader/round-trip controls."""
import hashlib,io,json,tempfile
from pathlib import Path
from examples.xlsx_chart_display_receipt import inspect,compare

def make(hidden,blank):
    import xlsxwriter
    o=io.BytesIO();w=xlsxwriter.Workbook(o,{'in_memory':True});s=w.add_worksheet('Report')
    s.write_column('A1',['one','two','three','four']);s.write_column('B1',[5,None,11,3]);s.set_row(2,options={'hidden':True})
    c=w.add_chart({'type':'line'});c.add_series({'categories':'=Report!$A$1:$A$4','values':'=Report!$B$1:$B$4'});c.show_blanks_as(blank)
    if hidden:c.show_hidden_data()
    s.insert_chart('D2',c);w.close();return o.getvalue()

def run():
    import openpyxl,xlsxwriter
    with tempfile.TemporaryDirectory(prefix='chart-display-replay-') as td:
        p=Path(td);sources={};rows=[]
        for hidden in (False,True):
            for blank in ('gap','zero','span'):
                name=f'{int(hidden)}-{blank}';a=p/(name+'.xlsx');a.write_bytes(make(hidden,blank));sources[name]=a
                wb=openpyxl.load_workbook(a);s=wb['Report'];chart=s._charts[0];data=list(s.values)
                b=p/(name+'-resave.xlsx');wb.save(b);resaved=openpyxl.load_workbook(b);r=compare(a,b,'Report',hashlib.sha256(a.read_bytes()).hexdigest())
                rows.append({'source':name,'intent_hidden':hidden,'intent_blank':blank,
                             'reader_visible_only':chart.visible_cells_only,'reader_blanks':chart.display_blanks,
                             'source_policy':r['approved_policy'],'resaved_policy':r['observed_policy'],
                             'binding_equal':r['binding_equal'],'literal_cells_equal':data==list(resaved['Report'].values),
                             'hidden_row_equal':s.row_dimensions[3].hidden==resaved['Report'].row_dimensions[3].hidden,
                             'matched':r['matches'],'changed':r['changed']})
        matrix=[]
        for n,a in sources.items():
            pin=hashlib.sha256(a.read_bytes()).hexdigest()
            for m,b in sources.items():
                r=compare(a,b,'Report',pin);matrix.append({'approved':n,'candidate':m,'matched':r['matches'],'binding_equal':r['binding_equal']})
        # Independent explicit false and gap are preserved on an actual native save.
        original=openpyxl.load_workbook(sources['1-gap']);chart=original['Report']._charts[0];chart.visible_cells_only=False;chart.display_blanks='gap';x=p/'explicit.xlsx';original.save(x)
        reopened=openpyxl.load_workbook(x);y=p/'explicit-resave.xlsx';reopened.save(y)
        r=compare(x,y,'Report',hashlib.sha256(x.read_bytes()).hexdigest())
        return {'xlsxwriter':xlsxwriter.__version__,'openpyxl':openpyxl.__version__,'roundtrips':rows,'matrix':matrix,'explicit_control':{'policy':r['approved_policy'],'matched':r['matches']}}
if __name__=='__main__':print(json.dumps(run(),sort_keys=True,indent=2))
