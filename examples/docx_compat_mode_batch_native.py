import io
import json
import docx
from docx.oxml.ns import qn
from examples.test_docx_compat_mode_batch import exercise


def make(mode):
    d = docx.Document()
    d.add_paragraph("Invented report")
    for setting in d.settings.element.xpath(".//w:compatSetting"):
        if setting.get(qn("w:name")) == "compatibilityMode" and setting.get(qn("w:uri")) == "http://schemas.microsoft.com/office/word":
            setting.set(qn("w:val"), mode)
    b = io.BytesIO()
    d.save(b)
    return b.getvalue()


results = exercise(make)
assert results == [(0, ["match", "match"]), (1, ["different", "different"]),
                   (1, ["missing", "different"]), (2, ["missing", "unavailable"]),
                   "source pin rejected"]
print(json.dumps({"docx": docx.__version__, "results": results}, sort_keys=True))
