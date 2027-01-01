"""Generate invented macro-free Word packages and test actual python-docx import."""
from hashlib import sha256
import json
from pathlib import Path
import tempfile
from zipfile import ZipFile
import docx
from examples.docx_template_kind import CT,DOTX,DOCX,convert,review


def study():
    rows=[]
    with tempfile.TemporaryDirectory() as td:
        d=Path(td)
        for i in range(6):
            doc=docx.Document()
            doc.add_heading("Invented template",0)
            doc.add_paragraph(f"Control {i}")
            if i%2:doc.add_table(rows=2,cols=2).cell(0,0).text="TEST"
            if i>=3:doc.sections[0].header.paragraphs[0].text="Header test"
            original=d/f"{i}.docx";doc.save(original)
            template=d/f"{i}.dotx"
            renamed=d/f"{i}-rename.docx"
            delivered=d/f"{i}-new.docx"
            with ZipFile(original) as a, ZipFile(template,"w") as b:
                for item in a.infolist():
                    raw=a.read(item)
                    b.writestr(item,raw.replace(DOCX.encode(),DOTX.encode()) if item.filename==CT else raw)
            renamed.write_bytes(template.read_bytes())
            statuses=[]
            for name in (template,renamed):
                try: docx.Document(name);statuses.append(True)
                except ValueError:statuses.append(False)
            pin=sha256(template.read_bytes()).hexdigest()
            result=convert(template,delivered,pin)
            reopened=docx.Document(delivered)
            rows.append({"case":i,"template_opens":statuses[0],"renamed_opens":statuses[1],
                         "converted_matches":result["matched"],"paragraphs_match":[p.text for p in reopened.paragraphs]==[p.text for p in doc.paragraphs],
                         "table_count_matches":len(reopened.tables)==len(doc.tables),
                         "source_unchanged":sha256(template.read_bytes()).hexdigest()==pin,
                         "rename_matches":review(template,renamed,pin)["matched"]})
    return {"version":docx.__version__,"rows":rows}


if __name__=="__main__":
    print(json.dumps(study(),sort_keys=True,indent=2))
