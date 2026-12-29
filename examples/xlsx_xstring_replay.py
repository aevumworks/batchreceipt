"""Replay fictional literal fields with distinct native XLSX writer/reader pairs."""
import hashlib
import json
import tempfile
from importlib.metadata import version
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

VALUES = (
    "a\nb", "a\rb", "a\r\nb", "a\tb", "_x000D_", "_x000A_",
    "_x005F_", "_x0041_", "_X000D_", "_x005F_x000D_", "😀",
    "\u2028", "\u2029", "a\u00a0b", "\ufeff", " ", "",
)
MODES = ("xlsxwriter_inline", "xlsxwriter_shared", "openpyxl_inline")
NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


def write_fixture(path, mode):
    import openpyxl
    import xlsxwriter

    if mode == "openpyxl_inline":
        workbook = openpyxl.Workbook(write_only=True)
        sheet = workbook.create_sheet("Data")
        for i, value in enumerate(VALUES):
            sheet.append([str(i), value])
        workbook.save(path)
    elif mode in MODES:
        with xlsxwriter.Workbook(path, {"constant_memory": mode == "xlsxwriter_inline"}) as workbook:
            sheet = workbook.add_worksheet("Data")
            for i, value in enumerate(VALUES):
                if sheet.write_string(i, 0, str(i)) or sheet.write_string(i, 1, value):
                    raise RuntimeError("literal fixture write failed")
    else:
        raise ValueError("unknown fixture")


def native_xml_text(path):
    with ZipFile(path) as archive:
        root = ET.fromstring(archive.read("xl/worksheets/sheet1.xml"))
        shared = []
        if "xl/sharedStrings.xml" in archive.namelist():
            table = ET.fromstring(archive.read("xl/sharedStrings.xml"))
            shared = ["".join(t.text or "" for t in s.iter(NS + "t")) for s in table.iter(NS + "si")]
        result = {}
        for cell in root.iter(NS + "c"):
            kind = cell.attrib.get("t")
            if kind == "s":
                text = shared[int(cell.findtext(NS + "v"))]
            elif kind == "inlineStr":
                text = "".join(t.text or "" for t in cell.iter(NS + "t"))
            else:
                raise RuntimeError("unexpected fixture cell kind")
            result[cell.attrib["r"]] = [kind, text]
        return result


def read_openpyxl(path):
    import openpyxl

    book = openpyxl.load_workbook(path, read_only=True, data_only=False)
    try:
        return list(book["Data"].values)
    finally:
        book.close()


def read_calamine(path):
    from python_calamine import CalamineWorkbook

    book = CalamineWorkbook.from_path(str(path))
    try:
        return book.get_sheet_by_name("Data").to_python()
    finally:
        book.close()


def replay():
    import openpyxl

    cases = []
    with tempfile.TemporaryDirectory(prefix="xlsx-xstring-") as directory:
        for mode in MODES:
            path = Path(directory) / (mode + ".xlsx")
            write_fixture(path, mode)
            before = hashlib.sha256(path.read_bytes()).hexdigest()
            xml = native_xml_text(path)
            observations = {"openpyxl": read_openpyxl(path), "calamine": read_calamine(path)}
            if hashlib.sha256(path.read_bytes()).hexdigest() != before:
                raise RuntimeError("reader changed workbook")
            for key, rows in observations.items():
                if len(rows) != len(VALUES) or any(len(r) != 2 or r[0] != str(i) for i, r in enumerate(rows)):
                    raise RuntimeError("fixture row identity differs: " + key)
            for i, value in enumerate(VALUES):
                cells = {key: rows[i][1] for key, rows in observations.items()}
                cases.append({
                    "writer": mode, "index": i, "source": value,
                    "xml_text": xml[f"B{i+1}"][1], "xml_kind": xml[f"B{i+1}"][0],
                    "readers": cells, "exact": {key: type(v) is str and v == value for key, v in cells.items()},
                })
    totals = {
        mode: {reader: sum(c["exact"][reader] for c in cases if c["writer"] == mode)
               for reader in ("openpyxl", "calamine")}
        for mode in MODES
    }
    from examples.csv_literal_xlsx import XSTRING_LIKE

    supported = [c for c in cases if c["writer"] == "xlsxwriter_inline"
                 and "\r" not in c["source"] and not XSTRING_LIKE.search(c["source"])]
    if len(supported) != 9 or not all(all(c["exact"].values()) for c in supported):
        raise RuntimeError("supported subset differs from native readers")
    return {
        "supported_inline_fields": len(supported), "workbooks_unchanged": True,
        "schema": 1, "fictional_only": True,
        "versions": {name: version(name) for name in ("openpyxl", "XlsxWriter", "python-calamine")},
        "lxml_writer": openpyxl.LXML, "case_count": len(cases),
        "comparisons": len(cases) * 2, "exact_counts": totals,
        "cases": cases,
    }


if __name__ == "__main__":
    print(json.dumps(replay(), ensure_ascii=True, indent=2, sort_keys=True))
