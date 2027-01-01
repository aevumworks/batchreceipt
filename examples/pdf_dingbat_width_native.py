"""Actual invented PDF text extraction with independent standard font metric reference."""
import io,json
from pypdf import PdfReader
from reportlab.pdfbase import _fontdata
from examples.pdf_dingbat_width_receipt import review,native_widths

def pdf(code,width,size,gap,declared):
    pos=72+size*width/1000+gap*size
    content=f"BT /F2 {size} Tf 72 700 Td <{code:02X}> Tj ET BT /F1 {size} Tf {pos:.6f} 700 Td (CHECK) Tj ET"
    font="<< /Type /Font /Subtype /Type1 /BaseFont /ZapfDingbats"+(f" /FirstChar {code} /LastChar {code} /Widths [{width}]" if declared else "")+" >>"
    objects=["<< /Type /Catalog /Pages 2 0 R >>","<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
             "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 5 0 R /F2 6 0 R >> >> /Contents 4 0 R >>",
             f"<< /Length {len(content)} >>\nstream\n{content}\nendstream",
             "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",font]
    out=bytearray(b"%PDF-1.4\n");offsets=[]
    for n,obj in enumerate(objects,1):
        offsets.append(len(out));out+=f"{n} 0 obj\n{obj}\nendobj\n".encode("ascii")
    xref=len(out);out+=f"xref\n0 {len(objects)+1}\n0000000000 65535 f \n".encode()
    for offset in offsets:out+=f"{offset:010d} 00000 n \n".encode()
    out+=f"trailer\n<< /Size {len(objects)+1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return bytes(out)

def replay():
    enc=_fontdata.encodings["ZapfDingbatsEncoding"];metric=_fontdata.widthsByFontGlyph["ZapfDingbats"]
    rows=[]
    for code in (33,34,35,70,108,161):
        width=metric[enc[code]]
        for size in (10,16):
            for gap in (0.5,0.8):
                for declared in (False,True):
                    raw=pdf(code,width,size,gap,declared)
                    r=review({str(code):width},native_widths(raw,1,"/F2",{str(code):width}))
                    text=PdfReader(io.BytesIO(raw)).pages[0].extract_text()
                    rows.append({"code":code,"size":size,"gap_em":gap,"declared":declared,"width":r["rows"][0],"separated":text.endswith(" CHECK")})
    return rows
if __name__=="__main__":print(json.dumps(replay(),sort_keys=True,indent=2))
