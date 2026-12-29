"""Explicit two-header CSV import and in-memory DataFrame acceptance."""
import hashlib
from examples.csv_multiheader_receipt import _read,MAX_BYTES,MAX_CELLS


def _approved(source,pin):
    if not isinstance(source,bytes) or len(source)>MAX_BYTES or hashlib.sha256(source).hexdigest()!=pin:
        raise ValueError("bounded approved source required")
    return _read(source,ragged=True)


def load_frame(source,pin):
    """Build from the declared CSV interpretation, never infer an index-name row."""
    import pandas as pd
    (top,lower),rows,_=_approved(source,pin)
    columns=pd.MultiIndex.from_tuples(list(zip(top[1:],lower[1:])),names=[top[0],None])
    return pd.DataFrame(list(rows.values()),index=pd.Index(list(rows),dtype=object),
                        columns=columns,dtype=object)


def review_frame(source,pin,frame):
    """Compare actual consumer rows and literal values rather than CSV re-export."""
    import pandas as pd
    (top,lower),expected,_=_approved(source,pin)
    if not isinstance(frame,pd.DataFrame) or frame.shape[0]*max(1,frame.shape[1])>MAX_CELLS:
        raise ValueError("bounded DataFrame required")
    expected_pairs=list(zip(top[1:],lower[1:]))
    headers=(isinstance(frame.columns,pd.MultiIndex) and frame.columns.nlevels==2 and
             list(frame.columns)==expected_pairs)
    column_names=headers and list(frame.columns.names)==[top[0],None]
    if isinstance(frame.index,pd.MultiIndex):raise ValueError("single literal index required")
    keys=list(frame.index)
    if any(type(k) is not str for k in keys) or len(set(keys))!=len(keys):
        raise ValueError("unique literal string row keys required")
    actual_roster=keys==list(expected)
    index_name=frame.index.name is None
    changed=None
    if headers:
        changed=0
        for key,values in zip(keys,frame.itertuples(index=False,name=None)):
            if key not in expected:
                continue
            for wanted,got in zip(expected[key],values):
                if type(got) is str:
                    actual=got
                elif pd.api.types.is_scalar(got) and bool(pd.isna(got)):
                    # Same explicit trailing-absence/blank-cell policy.
                    actual=""
                else:
                    # Numeric and other typed values are not literal strings.
                    changed+=1
                    continue
                changed+=wanted!=actual
    return {"matched":bool(headers and column_names and actual_roster and index_name and changed==0),
            "column_pairs_match":bool(headers),"column_names_match":bool(column_names),
            "index_name_absent":index_name,"row_roster_matches":actual_roster,
            "expected_rows":len(expected),"observed_rows":len(keys),
            "missing_rows":len(set(expected)-set(keys)),"extra_rows":len(set(keys)-set(expected)),
            "changed_cells":changed}
