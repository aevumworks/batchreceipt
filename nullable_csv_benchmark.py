"""Measure the nullable CSV parser on an invented, exact 6-million-character table."""
import io
import json
from time import perf_counter
from batchreceipt import inspect_csv_stream,nullable_csv_rows

def replay():
    rows=4000
    note="说明a"*500+'"quoted\r\ntext'
    text='"id","description","empty"\r\n'+''.join(
        f'"{i}","'+note.replace('"','""')+'",\r\n' for i in range(rows))
    art={"kind":"csv","columns":["id","description","empty"],"expected_rows":rows,
        "expected_null_counts":{"empty":rows,"description":0}}
    start=perf_counter()
    result=inspect_csv_stream(io.StringIO(text,newline=""),art)
    seconds=perf_counter()-start
    assert result=="ok"
    parsed=iter(nullable_csv_rows(io.StringIO(text,newline="")))
    assert next(parsed)==art["columns"]
    for i,row in enumerate(parsed):assert row==[str(i),note,None]
    assert i+1==rows
    return {"status":result,"rows":rows,"decoded_characters":len(text),"all_values_equal":True,"seconds":seconds}
if __name__=="__main__":print(json.dumps(replay(),indent=2))
