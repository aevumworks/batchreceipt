"""Native text extraction of invented Courier runs with declared pen positions."""
from io import BytesIO
import json

def build(first,second,gap):
    from pypdf import PdfWriter
    from pypdf.generic import DictionaryObject,NameObject,DecodedStreamObject
    writer=PdfWriter();page=writer.add_blank_page(width=612,height=792)
    font=DictionaryObject({NameObject("/Type"):NameObject("/Font"),NameObject("/Subtype"):NameObject("/Type1"),NameObject("/BaseFont"):NameObject("/Courier")})
    page[NameObject("/Resources")]=DictionaryObject({NameObject("/Font"):DictionaryObject({NameObject("/F1"):writer._add_object(font)})})
    stream=DecodedStreamObject()
    stream.set_data(f"BT /F1 10 Tf 72 700 Td ({first}) Tj {len(first)*6+gap} 0 Td ({second}) Tj ET".encode("ascii"))
    page[NameObject("/Contents")]=writer._add_object(stream)
    out=BytesIO();writer.write(out);return out.getvalue()

def replay():
    import pypdf
    import hashlib
    rows=[]
    for first in ("ABCDEF","A BCDEF","A B C DEF","A B C D E F"):
        for gap in (0,5,8):
            second="GHI"
            pdf=build(first,second,gap);expected=first+(" " if gap else "")+second
            for width in (None,250,600,900):
                page=pypdf.PdfReader(BytesIO(pdf)).pages[0]
                text=page.extract_text(**({} if width is None else {"space_width":width}))
                rows.append({"first":first,"gap":gap,"width":width,"expected":expected,"observed":text,"match":text==expected})
    return {"pypdf":pypdf.__version__,"cases":rows}
if __name__=="__main__":print(json.dumps(replay(),sort_keys=True,separators=(",",":")))
